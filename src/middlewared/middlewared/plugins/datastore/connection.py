# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
from concurrent.futures import ThreadPoolExecutor
import re
import shutil
import time

from sqlalchemy import create_engine, text

from middlewared.service import private, Service

from middlewared.utils.db import FREENAS_DATABASE

thread_pool = ThreadPoolExecutor(1)


def regexp(expr, item):
    if item is None:
        return False

    reg = re.compile(expr, re.I)
    return reg.search(item) is not None


class DatastoreService(Service):

    class Config:
        private = True
        thread_pool = thread_pool

    engine = None
    connection = None

    @private
    def handle_constraint_violation(self, row, journal):
        self.logger.warning("Row %d in table %s violates foreign key constraint on table %s.",
                            row.rowid, row.table, row.parent)

        if row.table == "directoryservice_idmap_domain" and row.rowid <= 5 and row.parent == "system_certificate":
            """
            In commit 5265c8c49f8 a migration was written to use AUTOINCREMENT to ensure id uniqueness.
            In commit 85f5b97ec9a the aforementioned migration was modified to also fix potential constraint
            violation in this field.

            Since there was a gap between these two commits, it is impossible that the original
            migration without the subsequent revision and therefore the user's DB still contains the original
            constraint violation. This table entry is critical to the proper function of the AD
            plugin and since it is user-configurable, deletion cannot be repaired without manual
            intervention.
            """
            self.logger.warning("Removing certificate id for default idmap table entry.")
            self.connection.execute(text(
                f"UPDATE {row.table} SET idmap_domain_certificate_id = NULL WHERE rowid = {row.rowid}"
            ))
            return

        self.logger.warning("Deleting row %d from table %s.", row.rowid, row.table)
        op = f"DELETE FROM {row.table} WHERE rowid = {row.rowid}"
        self.connection.execute(text(op))
        journal.write(f'{op}\n')

    @private
    def setup(self):
        if self.connection is not None:
            self.connection.close()

        if self.engine is not None:
            self.engine.dispose()

        self.engine = create_engine(f'sqlite:///{FREENAS_DATABASE}')

        self.connection = self.engine.connect().execution_options(isolation_level="AUTOCOMMIT")
        self.connection.connection.create_function("REGEXP", 2, regexp)

        self.connection.connection.execute("PRAGMA foreign_keys=ON")

        if (constraint_violations := self.connection.execute(text("PRAGMA foreign_key_check")).fetchall()):
            ts = int(time.time())
            shutil.copy(FREENAS_DATABASE, f'{FREENAS_DATABASE}_{ts}.bak')

            with open(f'{FREENAS_DATABASE}_{ts}_journal.txt', 'w') as f:
                for row in constraint_violations:
                    self.handle_constraint_violation(row, f)

        self.connection.connection.execute("VACUUM")

    @private
    def execute(self, query, *params):
        if len(params) == 1 and isinstance(params[0], (list, tuple)):
            params = tuple(params[0])

        return self.connection.exec_driver_sql(query, params)

    @private
    def execute_write(self, stmt, options=None):
        options = options or {}
        options.setdefault('ha_sync', True)
        options.setdefault('return_last_insert_rowid', False)

        compiled = stmt.compile(self.engine, compile_kwargs={"render_postcompile": True})

        param_to_bind = {}
        if compiled._post_compile_expanded_state:
            for bind, parameters in compiled._post_compile_expanded_state.parameter_expansion.items():
                for parameter in parameters:
                    param_to_bind[parameter] = bind

        sql = compiled.string
        binds = []
        for param in compiled.positiontup:
            if compiled._post_compile_expanded_state:
                bind = compiled.binds[param_to_bind[param]]
                value = compiled._post_compile_expanded_state.parameters[param]
            else:
                bind = compiled.binds[param]
                value = bind.value
            bind_processor = bind.type.bind_processor(self.engine.dialect)
            if bind_processor:
                binds.append(bind_processor(value))
            else:
                binds.append(value)

        result = self.connection.exec_driver_sql(sql, tuple(binds))

        self.middleware.call_hook_inline("datastore.post_execute_write", sql, binds, options)

        if options['return_last_insert_rowid']:
            return self.connection.exec_driver_sql("SELECT last_insert_rowid()").scalar_one()

        return result

    @private
    def fetchall(self, query, params=None):
        if isinstance(query, str):
            bound = params or ()
            cursor = self.connection.exec_driver_sql(query, tuple(bound) if isinstance(bound, list) else bound)
        else:
            cursor = self.connection.execute(query, params or {})
        try:
            return list(cursor.mappings())
        finally:
            cursor.close()
