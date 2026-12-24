## AI-NOTICE:Schema-Version=0.1
## AI-NOTICE:Project=genasis
## AI-NOTICE:Modification=Product wording; upstream notices retained
<%
    ftp = render_ctx['ftp.config']
    if ftp["banner"]:
        banner = ftp["banner"]
    else:
        banner = "Welcome to TranscendNAS FTP Server"

%>\
${banner}
