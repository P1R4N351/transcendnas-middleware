# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import asyncio
import collections
import contextlib
import fcntl
import os
import queue
import select
import signal
import struct
import termios
import threading
import time
import uuid

from middlewared.api.base.server.ws_handler.base import BaseWebSocketHandler
from middlewared.service_exception import (
    CallError,
    ErrnoMixin,
    InstanceNotFound,
    MatchNotFound,
)
from middlewared.utils.os import close_fds, terminate_pid
from truenas_api_client import json

__all__ = ("ShellApplication",)

WS_SEND_TIMEOUT = 600

ShellResize = collections.namedtuple("ShellResize", ["cols", "rows"])


class ShellWorkerThread(threading.Thread):
    """
    Worker thread responsible for forking and running the shell
    and spawning the reader and writer threads.
    """

    def __init__(self, middleware, ws, input_queue, loop, username, as_root, options):
        self.middleware = middleware
        self.ws = ws
        self.input_queue = input_queue
        self.loop = loop
        self.shell_pid = None
        self.master_fd = None
        self.command, self.sudo_warning = self.get_command(username, as_root, options)
        self._die = False
        super(ShellWorkerThread, self).__init__(daemon=True)

    def get_command(self, username, as_root, options):
        allowed_options = ("vm_id", "app_name", "virt_instance_id")
        if all(options.get(k) for k in allowed_options):
            raise CallError(
                f'Only one option is supported from {", ".join(allowed_options)}'
            )

        if options.get("vm_id"):
            command = [
                "/usr/bin/virsh",
                "-c",
                "qemu+unix:///system?socket=/run/truenas_libvirt/libvirt-sock",
                "console",
                f'{options["vm_data"]["id"]}_{options["vm_data"]["name"]}',
            ]
            if not as_root:
                command = ["/usr/bin/sudo", "-H", "-u", username] + command
            return command, not as_root
        elif options.get("app_name"):
            command = [
                "/usr/bin/docker",
                "exec",
                "-it",
                options["container_id"],
                options.get("command", "/bin/bash"),
            ]
            if not as_root:
                command = ["/usr/bin/sudo", "-H", "-u", username] + command
            return command, not as_root
        elif options.get("virt_instance_id"):
            command = [
                "/usr/bin/incus",
                "console" if options.get("use_console") else "exec",
                options["virt_instance_id"]
            ]
            if options.get("command"):
                command.append(options["command"])
            if not as_root:
                command = ["/usr/bin/sudo", "-H", "-u", username] + command
            return command, not as_root
        else:
            return ["/usr/bin/login", "-p", "-f", username], False

    def resize(self, cols, rows):
        self.input_queue.put(ShellResize(cols, rows))

    def _shell_alive(self):
        pid = self.shell_pid
        if pid is None:
            return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        return True

    def run(self):
        self.shell_pid, self.master_fd = os.forkpty()
        if self.shell_pid == 0:
            close_fds(3)
            os.chdir("/root")
            env = {
                "TERM": "xterm",
                "HOME": "/root",
                "LANG": "en_US.UTF-8",
                "PATH": "/sbin:/bin:/usr/sbin:/usr/bin:/usr/local/sbin:/usr/local/bin:/root/bin",
                "LC_ALL": "C.UTF-8",
            }
            os.execve(self.command[0], self.command, env)

        # Terminal baudrate affects input queue size
        attr = termios.tcgetattr(self.master_fd)
        attr[4] = attr[5] = termios.B921600
        termios.tcsetattr(self.master_fd, termios.TCSANOW, attr)

        if self.sudo_warning:
            asyncio.run_coroutine_threadsafe(
                self.ws.send_bytes(
                    (
                        f"WARNING: Your user does not have sudo privileges so {self.command[4]} command will run\r\n"
                        f"on your behalf. This might cause permission issues.\r\n\r\n"
                    ).encode("utf-8")
                ),
                loop=self.loop,
            ).result()

        def reader():
            """
            Reader thread for reading from pty file descriptor
            and forwarding it to the websocket.
            """
            # run() closes master_fd only after this thread exits
            master_fd = self.master_fd
            shell_pid = self.shell_pid
            poller = select.poll()
            poller.register(master_fd, select.POLLIN)
            eio_deadline = None
            try:
                while not self._die:
                    # Use poll to wait for data (1 second timeout)
                    events = poller.poll(1000)  # timeout in milliseconds
                    if not events:
                        # Timeout, check if child is still alive
                        if self._shell_alive():
                            continue
                        break

                    try:
                        read = os.read(master_fd, 1024)
                    except OSError:
                        read = b""
                    if read == b"":
                        # EIO/EOF means no process has the slave open -- transient during login(1)
                        # vhangup+reopen. Fatal if the child is gone or the slave stays abandoned.
                        if not self._shell_alive():
                            break
                        if eio_deadline is None:
                            eio_deadline = time.monotonic() + 5
                        elif time.monotonic() >= eio_deadline:
                            self.middleware.logger.warning(
                                "%d: pty slave abandoned; terminating shell session", shell_pid
                            )
                            self.abort()
                            break
                        time.sleep(0.05)
                        continue

                    eio_deadline = None
                    fut = asyncio.run_coroutine_threadsafe(self.ws.send_bytes(read), loop=self.loop)
                    try:
                        fut.result(timeout=WS_SEND_TIMEOUT)
                    except TimeoutError:
                        # A stalled client that stops draining but keeps acking zero-window probes
                        # never fails at the TCP level, so the send must be bounded here.
                        # This can in principle happen if browser freezes tab with webshell while it's
                        # doing work.
                        fut.cancel()
                        raise
            except BaseException:
                # BaseException: CancelledError from the ws send must not kill this thread
                # silently; during teardown the ws may already be closed, which is not an error.
                if not self._die:
                    self.middleware.logger.error("Error in ShellWorkerThread.reader", exc_info=True)
                    self.abort()
            finally:
                poller.unregister(master_fd)

        def writer():
            """
            Writer thread for reading from input_queue and write to
            the shell pty file descriptor.
            """
            # run() closes master_fd only after this thread exits
            master_fd = self.master_fd
            try:
                while not self._die:
                    try:
                        get = self.input_queue.get(timeout=1)
                        if get is None:
                            # shutdown sentinel from abort()/run()
                            break

                        if isinstance(get, ShellResize):
                            fcntl.ioctl(
                                master_fd,
                                termios.TIOCSWINSZ,
                                struct.pack("HHHH", get.rows, get.cols, 0, 0),
                            )
                        else:
                            os.write(master_fd, get)
                    except queue.Empty:
                        # If we timeout waiting in input query lets make sure
                        # the shell process is still alive
                        if not self._shell_alive():
                            break
                    except OSError:
                        # EIO means no process has the slave open -- transient during login(1)
                        # vhangup+reopen. Fatal only if the child is gone.
                        if not self._shell_alive():
                            break
                        time.sleep(0.05)
            except BaseException:
                self.middleware.logger.error(
                    "Error in ShellWorkerThread.writer", exc_info=True
                )
                self.abort()

        t_reader = t_writer = None
        try:
            if self._die:
                # abort() ran before the fork and had no pid to kill. Kill the pid directly: the
                # child may not have called setsid() yet, so its process group may still be ours.
                # The reap below collects the zombie immediately.
                with contextlib.suppress(ProcessLookupError):
                    os.kill(self.shell_pid, signal.SIGKILL)

            t_reader = threading.Thread(target=reader, daemon=True)
            t_reader.start()

            t_writer = threading.Thread(target=writer, daemon=True)
            t_writer.start()

            # Reap the child so terminate_pid() and the threads' liveness checks see it exit;
            # abort() unblocks this by killing the child. WNOHANG polling so an unkillable
            # (D-state) child cannot strand this thread and the fds it owns forever.
            give_up_at = None
            while True:
                try:
                    if os.waitpid(self.shell_pid, os.WNOHANG)[0]:
                        self.shell_pid = None
                        break
                except ChildProcessError:
                    self.shell_pid = None
                    break

                if self._die:
                    if give_up_at is None:
                        give_up_at = time.monotonic() + 5
                    elif time.monotonic() >= give_up_at:
                        self.middleware.logger.error(
                            "%d: shell child did not exit after kill; abandoning reap", self.shell_pid
                        )
                        break

                time.sleep(0.2 if self._die else 1)
        except BaseException:
            self.middleware.logger.error("Error in ShellWorkerThread.run", exc_info=True)
            self.abort()
        finally:
            # Close master_fd only after both threads have exited; closing
            # earlier lets the fd number be recycled under them.
            self.input_queue.put(None)
            if t_reader is not None:
                t_reader.join()
            if t_writer is not None:
                t_writer.join()
            self.close_master_fd()
            asyncio.run_coroutine_threadsafe(self.ws.close(), self.loop)

    def die(self):
        self._die = True

    def abort(self):
        # Signal the threads; run() joins them and closes master_fd
        self.die()
        self.input_queue.put(None)

        # Close websocket
        asyncio.run_coroutine_threadsafe(self.ws.close(), self.loop)

        # Child death wakes the reader (EOF/HUP) and the waitpid() in run()
        if self.shell_pid:
            with contextlib.suppress(ProcessLookupError):
                terminate_pid(self.shell_pid, timeout=2, use_pgid=True)

    def close_master_fd(self):
        # Atomic swap so that concurrent calls don't race to close the same fd (GIL makes the swap atomic).
        fd, self.master_fd = self.master_fd, None
        if fd is not None:
            with contextlib.suppress(OSError):
                os.close(fd)


class ShellConnectionData:
    id = None
    t_worker = None


class ShellApplication:
    shells = {}

    def __init__(self, middleware):
        self.middleware = middleware

    async def ws_handler(self, request):
        ws, prepared = await self.middleware.create_and_prepare_ws(request)
        if not prepared:
            return ws

        handler = BaseWebSocketHandler(self.middleware)
        origin = await handler.get_origin(request)
        if not await self.middleware.ws_can_access(ws, origin):
            return ws

        conndata = ShellConnectionData()
        conndata.id = str(uuid.uuid4())

        try:
            await self.run(ws, origin, conndata)
        except Exception:
            if conndata.t_worker:
                await self.worker_kill(conndata.t_worker)
        finally:
            self.shells.pop(conndata.id, None)
            return ws

    async def run(self, ws, origin, conndata):
        # Each connection will have its own input queue
        input_queue = queue.Queue()
        authenticated = False

        async for msg in ws:
            if authenticated:
                # Add content of every message received in input queue
                input_queue.put(msg.data)
            else:
                try:
                    data = json.loads(msg.data)
                except json.decoder.JSONDecodeError:
                    continue

                token = data.get("token")
                if not token:
                    continue

                token = await self.middleware.call(
                    "auth.get_token_for_shell_application", token, origin
                )
                if not token:
                    await ws.send_json(
                        {
                            "msg": "failed",
                            "error": {
                                "error": ErrnoMixin.ENOTAUTHENTICATED,
                                "reason": "Invalid token",
                            },
                        }
                    )
                    continue

                authenticated = True

                options = data.get("options", {})
                if options.get("vm_id"):
                    options["vm_data"] = await self.middleware.call(
                        "vm.get_instance", options["vm_id"]
                    )
                if options.get("virt_instance_id"):
                    try:
                        virt_instance = await self.middleware.call(
                            "virt.instance.get_instance", options["virt_instance_id"]
                        )
                        options["instance_type"] = virt_instance["type"]
                        if virt_instance["type"] == "VM":
                            if virt_instance["status"] != "RUNNING":
                                raise CallError("Virt instance must be running.")
                            options.setdefault("use_console", True)
                            if options["use_console"]:
                                options["command"] = None
                            else:
                                options["command"] = options.get("command") or "/bin/sh"
                        elif not options.get("command"):
                            command = await self.middleware.call("virt.instance.get_shell", options["virt_instance_id"])
                            if not command:
                                command = "/bin/sh"
                            options["command"] = command
                    except InstanceNotFound:
                        raise CallError("Provided instance id is not valid")
                if options.get("app_name"):
                    if not options.get("container_id"):
                        raise CallError("Container id must be specified")
                    if options["container_id"] not in await self.middleware.call(
                        "app.container_console_choices", options["app_name"]
                    ):
                        raise CallError("Provided container id is not valid")

                # By default we want to run virsh with user's privileges and assume all "permission denied"
                # errors this can cause, unless the user has a sudo permission for all commands; in that case, let's
                # run them straight with root privileges.
                as_root = False
                try:
                    user = await self.middleware.call(
                        "user.query",
                        [["username", "=", token["username"]], ["local", "=", True]],
                        {"get": True},
                    )
                except MatchNotFound:
                    # Currently only local users can be sudoers
                    pass
                else:
                    if (
                        "ALL" in user["sudo_commands"]
                        or "ALL" in user["sudo_commands_nopasswd"]
                    ):
                        as_root = True
                    else:
                        for group in await self.middleware.call(
                            "group.query",
                            [["id", "in", user["groups"]], ["local", "=", True]],
                        ):
                            if (
                                "ALL" in group["sudo_commands"]
                                or "ALL" in group["sudo_commands_nopasswd"]
                            ):
                                as_root = True
                                break

                conndata.t_worker = ShellWorkerThread(
                    middleware=self.middleware,
                    ws=ws,
                    input_queue=input_queue,
                    loop=asyncio.get_event_loop(),
                    username=token["username"],
                    as_root=as_root,
                    options=options,
                )
                conndata.t_worker.start()

                self.shells[conndata.id] = conndata.t_worker

                await ws.send_json(
                    {
                        "msg": "connected",
                        "id": conndata.id,
                    }
                )

        # If connection was not authenticated, return earlier
        if not authenticated:
            return ws

        if conndata.t_worker:
            self.middleware.create_task(self.worker_kill(conndata.t_worker))

        return ws

    async def worker_kill(self, t_worker):
        await self.middleware.run_in_thread(t_worker.abort)
