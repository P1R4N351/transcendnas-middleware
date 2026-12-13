## AI-NOTICE:Schema-Version=0.1
## AI-NOTICE:License=LGPL-3.0-only
## AI-NOTICE:Project=truenas-middleware
## AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
<%
    smart_config_interval = middleware.call_sync('smart.config')['interval']
%>\
debian:
  name: smart
  log_path: '/var/lib/smartmontools/'
  age: ${smart_config_interval}
