## AI-NOTICE:Schema-Version=0.1
## AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
## AI-NOTICE:License=LGPL-3.0-only
## AI-NOTICE:Project=truenas-middleware
## AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
<%
	buildtime = middleware.call_sync('system.build_time')
	motd = middleware.call_sync('system.advanced.config')['motd']
	# Preserve custom messages while replacing the inherited factory greeting.
	if motd == 'Welcome to TrueNAS':
		motd = 'Welcome to TranscendNAS'
%>\

	TranscendNAS © ${buildtime.year} Transcend Spectrum Inc.
	Independent storage appliance project.
	Includes software © iXsystems, Inc. and other contributors.
	Components retain their respective licences and copyright notices.

	Project, documentation, and source: https://github.com/P1R4N351/TranscendNAS

Use the TranscendNAS WebUI, CLI, or API for managed configuration.
Direct edits to generated configuration may be overwritten.

% if motd:
${motd}
% endif
