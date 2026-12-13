-- AI-NOTICE:Schema-Version=0.1
-- AI-NOTICE:License=LGPL-3.0-only
-- AI-NOTICE:Project=truenas-middleware
-- AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
-- Factory schema at Alembic revision 9fbe2e3c32b6.
PRAGMA foreign_keys=OFF;
BEGIN TRANSACTION;
CREATE TABLE "account_api_key" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	user_identifier VARCHAR(200) DEFAULT 'LEGACY_API_KEY' NOT NULL,
	expiry INTEGER DEFAULT '0' NOT NULL,
	name VARCHAR(200) NOT NULL,
	"key" TEXT NOT NULL,
	created_at DATETIME NOT NULL
);
CREATE TABLE "account_bsdgroupmembership" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	bsdgrpmember_group_id INTEGER NOT NULL,
	bsdgrpmember_user_id INTEGER NOT NULL,
	CONSTRAINT fk_account_bsdgroupmembership_bsdgrpmember_group_id_account_bsdgroups FOREIGN KEY(bsdgrpmember_group_id) REFERENCES account_bsdgroups (id) ON DELETE CASCADE,
	CONSTRAINT fk_account_bsdgroupmembership_bsdgrpmember_user_id_account_bsdusers FOREIGN KEY(bsdgrpmember_user_id) REFERENCES account_bsdusers (id) ON DELETE CASCADE
);
INSERT INTO "account_bsdgroupmembership" VALUES(1,6,17);
INSERT INTO "account_bsdgroupmembership" VALUES(2,40,1);
CREATE TABLE "account_bsdgroups" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	bsdgrp_gid INTEGER NOT NULL,
	bsdgrp_group VARCHAR(120) NOT NULL,
	bsdgrp_builtin BOOLEAN NOT NULL,
	bsdgrp_smb BOOLEAN NOT NULL,
	bsdgrp_sudo_commands TEXT DEFAULT '[]' NOT NULL,
	bsdgrp_sudo_commands_nopasswd TEXT DEFAULT '[]' NOT NULL, bsdgrp_userns_idmap INTEGER DEFAULT '0' NOT NULL,
	CONSTRAINT uq_account_bsdgroups_bsdgrp_group UNIQUE (bsdgrp_group)
);
INSERT INTO "account_bsdgroups" VALUES(1,0,'wheel',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(2,1,'daemon',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(3,2,'kmem',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(4,3,'sys',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(5,4,'tty',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(6,5,'operator',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(7,6,'mail',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(8,7,'bin',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(9,8,'news',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(10,9,'man',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(11,13,'games',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(12,14,'ftp',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(13,20,'staff',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(14,22,'sshd',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(15,25,'smmsp',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(16,26,'mailnull',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(17,31,'guest',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(18,53,'bind',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(19,62,'proxy',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(20,63,'authpf',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(21,64,'_pflogd',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(22,65,'_dhcp',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(23,66,'uucp',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(24,68,'dialer',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(25,69,'network',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(26,77,'audit',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(27,80,'www',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(28,65533,'nogroup',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(29,65534,'nobody',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(30,200,'avahi',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(31,201,'messagebus',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(32,845,'hast',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(33,78,'ladvd',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(34,666,'webdav',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(35,469,'consul',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(36,472,'nomad',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(37,473,'minio',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(39,389,'nslcd',1,0,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(40,544,'builtin_administrators',1,1,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(41,951,'truenas_readonly_administrators',1,1,'[]','[]',0);
INSERT INTO "account_bsdgroups" VALUES(42,952,'truenas_sharing_administrators',1,1,'[]','[]',0);
CREATE TABLE "account_bsdusers" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	bsdusr_uid INTEGER NOT NULL,
	bsdusr_username VARCHAR(16) NOT NULL,
	bsdusr_unixhash VARCHAR(128) NOT NULL,
	bsdusr_smbhash VARCHAR(128) NOT NULL,
	bsdusr_home VARCHAR(255) NOT NULL,
	bsdusr_shell VARCHAR(120) NOT NULL,
	bsdusr_full_name VARCHAR(120) NOT NULL,
	bsdusr_builtin BOOLEAN NOT NULL,
	bsdusr_password_disabled BOOLEAN NOT NULL,
	bsdusr_locked BOOLEAN NOT NULL,
	bsdusr_group_id INTEGER NOT NULL,
	bsdusr_email VARCHAR(254),
	bsdusr_smb BOOLEAN NOT NULL,
	bsdusr_sudo_commands TEXT DEFAULT '[]' NOT NULL,
	bsdusr_sudo_commands_nopasswd TEXT DEFAULT '[]' NOT NULL, bsdusr_ssh_password_enabled BOOLEAN DEFAULT '0' NOT NULL, bsdusr_userns_idmap INTEGER DEFAULT '0' NOT NULL, bsdusr_last_password_change INTEGER, bsdusr_password_history TEXT,
	CONSTRAINT uq_account_bsdusers_bsdusr_username UNIQUE (bsdusr_username),
	FOREIGN KEY(bsdusr_group_id) REFERENCES account_bsdgroups (id)
);
INSERT INTO "account_bsdusers" VALUES(1,0,'root','*','*','/root','/usr/bin/zsh','root',1,0,0,1,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(2,1,'daemon','*','*','/root','/usr/sbin/nologin','Owner of many system processes',1,0,0,2,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(3,2,'operator','*','*','/','/usr/sbin/nologin','System &',1,0,0,6,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(4,3,'bin','*','*','/','/usr/sbin/nologin','Binaries Commands and Source',1,0,0,8,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(5,4,'tty','*','*','/','/usr/sbin/nologin','Tty Sandbox',1,0,0,28,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(6,5,'kmem','*','*','/','/usr/sbin/nologin','KMem Sandbox',1,0,0,3,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(7,7,'games','*','*','/','/usr/sbin/nologin','Games pseudo-user',1,0,0,11,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(8,8,'news','*','*','/','/usr/sbin/nologin','News Subsystem',1,0,0,9,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(9,9,'man','*','*','/usr/share/man','/usr/sbin/nologin','Mister Man Pages',1,0,0,10,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(10,22,'sshd','*','*','/var/empty','/usr/sbin/nologin','Secure Shell Daemon',1,0,0,14,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(11,25,'smmsp','*','*','/var/spool/clientmqueue','/usr/sbin/nologin','Sendmail Submission User',1,0,0,15,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(12,26,'mailnull','*','*','/var/spool/mqueue','/usr/sbin/nologin','Sendmail Default User',1,0,0,16,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(13,53,'bind','*','*','/','/usr/sbin/nologin','Bind Sandbox',1,0,0,18,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(14,62,'proxy','*','*','/nonexistent','/usr/sbin/nologin','Packet Filter pseudo-user',1,0,0,19,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(15,64,'_pflogd','*','*','/var/empty','/usr/sbin/nologin','pflogd privsep user',1,0,0,21,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(16,65,'_dhcp','*','*','/var/empty','/usr/sbin/nologin','dhcp programs',1,0,0,22,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(17,66,'uucp','*','*','/var/spool/uucppublic','/usr/local/libexec/uucp/uucico','UUCP pseudo-user',1,0,0,23,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(18,68,'pop','*','*','/nonexistent','/usr/sbin/nologin','Post Office Owner',1,0,0,7,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(19,80,'www','*','*','/nonexistent','/usr/sbin/nologin','World Wide Web Owner',1,0,0,27,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(20,65534,'nobody','*','*','/nonexistent','/usr/sbin/nologin','Unprivileged user',1,0,0,29,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(21,200,'avahi','*','*','/nonexistent','/usr/sbin/nologin','avahi user',1,0,0,30,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(22,201,'messagebus','*','*','/nonexistent','/usr/sbin/nologin','messagebus user',1,0,0,31,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(23,14,'ftp','*','*','/nonexistent','/bin/csh','',1,0,0,12,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(24,78,'auditdistd','*','*','/var/empty','/usr/sbin/nologin','Auditdistd unprivileged user',1,0,0,26,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(25,845,'hast','*','*','/var/empty','/usr/sbin/nologin','HAST unprivileged user',1,0,0,32,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(26,79,'ladvd','*','*','/var/empty','/usr/sbin/nologin','ladvd user',1,0,0,33,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(27,666,'webdav','*','*','/var/empty','/usr/sbin/nologin','WebDAV Anonymous User',1,0,0,34,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(28,469,'consul','*','*','/var/tmp/consul','/usr/sbin/nologin','Consul Daemon',1,0,0,35,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(29,472,'nomad','*','*','/var/tmp/nomad','/usr/sbin/nologin','Nomad Daemon',1,0,0,36,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(30,473,'minio','*','*','/var/tmp/minio','/usr/sbin/nologin','Minio Daemon',1,0,0,37,'',0,'[]','[]',0,0,NULL,NULL);
INSERT INTO "account_bsdusers" VALUES(32,389,'nslcd','*','*','/var/tmp/nslcd','/usr/sbin/nologin','Nslcd Daemon',1,0,0,39,'',0,'[]','[]',0,0,NULL,NULL);
CREATE TABLE account_bsdusers_webui_attribute (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	uid INTEGER NOT NULL,
	attributes TEXT NOT NULL,
	CONSTRAINT uq_account_bsdusers_webui_attribute_uid UNIQUE (uid)
);
CREATE TABLE "account_privilege" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	builtin_name VARCHAR(200),
	name VARCHAR(200) NOT NULL,
	local_groups TEXT NOT NULL,
	ds_groups TEXT NOT NULL,
	web_shell BOOLEAN NOT NULL,
	roles TEXT DEFAULT '[]' NOT NULL
);
INSERT INTO "account_privilege" VALUES(1,'LOCAL_ADMINISTRATOR','Local Administrator','[544]','[]',1,'["FULL_ADMIN"]');
INSERT INTO "account_privilege" VALUES(2,'READONLY_ADMINISTRATOR','Read-Only Administrator','[951]','[]',0,'["READONLY_ADMIN"]');
INSERT INTO "account_privilege" VALUES(3,'SHARING_ADMINISTRATOR','Sharing Administrator','[952]','[]',0,'["SHARING_ADMIN"]');
CREATE TABLE account_twofactor_user_auth (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	secret VARCHAR(16),
	user_id INTEGER, user_sid VARCHAR(255), interval INTEGER DEFAULT '30' NOT NULL, otp_digits INTEGER DEFAULT '6' NOT NULL,
	CONSTRAINT fk_account_twofactor_user_auth_user_id_account_bsdusers FOREIGN KEY(user_id) REFERENCES account_bsdusers (id) ON DELETE CASCADE
);
INSERT INTO "account_twofactor_user_auth" VALUES(1,NULL,1,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(2,NULL,2,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(3,NULL,3,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(4,NULL,4,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(5,NULL,5,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(6,NULL,6,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(7,NULL,7,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(8,NULL,8,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(9,NULL,9,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(10,NULL,10,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(11,NULL,11,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(12,NULL,12,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(13,NULL,13,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(14,NULL,14,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(15,NULL,15,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(16,NULL,16,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(17,NULL,17,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(18,NULL,18,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(19,NULL,19,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(20,NULL,20,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(21,NULL,21,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(22,NULL,22,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(23,NULL,23,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(24,NULL,24,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(25,NULL,25,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(26,NULL,26,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(27,NULL,27,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(28,NULL,28,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(29,NULL,29,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(30,NULL,30,NULL,30,6);
INSERT INTO "account_twofactor_user_auth" VALUES(31,NULL,32,NULL,30,6);
CREATE TABLE alembic_version (
	version_num VARCHAR(32) NOT NULL,
	CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);
INSERT INTO "alembic_version" VALUES('9fbe2e3c32b6');
CREATE TABLE app_registry (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	name VARCHAR(255) NOT NULL,
	description VARCHAR(512),
	username VARCHAR(255) NOT NULL,
	password VARCHAR(255) NOT NULL,
	uri VARCHAR(512) NOT NULL,
	CONSTRAINT uq_app_registry_uri UNIQUE (uri)
);
CREATE TABLE "directoryservice_activedirectory" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	ad_domainname VARCHAR(120) NOT NULL,
	ad_bindname VARCHAR(120) NOT NULL,
	ad_verbose_logging BOOLEAN NOT NULL,
	ad_allow_trusted_doms BOOLEAN NOT NULL,
	ad_use_default_domain BOOLEAN NOT NULL,
	ad_allow_dns_updates BOOLEAN NOT NULL,
	ad_disable_freenas_cache BOOLEAN NOT NULL,
	ad_site VARCHAR(120),
	ad_timeout INTEGER NOT NULL,
	ad_dns_timeout INTEGER NOT NULL,
	ad_nss_info VARCHAR(120),
	ad_enable BOOLEAN NOT NULL,
	ad_kerberos_realm_id INTEGER,
	ad_kerberos_principal VARCHAR(255) NOT NULL,
	ad_createcomputer VARCHAR(255) NOT NULL,
	ad_restrict_pam BOOLEAN NOT NULL,
	CONSTRAINT fk_directoryservice_activedirectory_ad_kerberos_realm_id_directoryservice_kerberosrealm FOREIGN KEY(ad_kerberos_realm_id) REFERENCES directoryservice_kerberosrealm (id) ON DELETE SET NULL
);
INSERT INTO "directoryservice_activedirectory" VALUES(1,'','',0,0,0,1,0,NULL,60,10,NULL,0,NULL,'','',0);
CREATE TABLE "directoryservice_idmap_domain" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	idmap_domain_name VARCHAR(120) NOT NULL,
	idmap_domain_dns_domain_name VARCHAR(255),
	idmap_domain_certificate_id INTEGER,
	idmap_domain_idmap_backend VARCHAR(120) NOT NULL,
	idmap_domain_options TEXT NOT NULL,
	idmap_domain_range_high INTEGER NOT NULL,
	idmap_domain_range_low INTEGER NOT NULL,
	CONSTRAINT fk_directoryservice_idmap_domain_idmap_domain_certificate_id_system_certificate FOREIGN KEY(idmap_domain_certificate_id) REFERENCES system_certificate (id),
	CONSTRAINT uq_directoryservice_idmap_domain_idmap_domain_dns_domain_name UNIQUE (idmap_domain_dns_domain_name),
	CONSTRAINT uq_directoryservice_idmap_domain_idmap_domain_name UNIQUE (idmap_domain_name)
);
INSERT INTO "directoryservice_idmap_domain" VALUES(1,'DS_TYPE_ACTIVEDIRECTORY',NULL,NULL,'rid','',200000000,100000001);
INSERT INTO "directoryservice_idmap_domain" VALUES(2,'DS_TYPE_LDAP',NULL,NULL,'ldap','{"ldap_base_dn": "", "ldap_user_dn": "", "ldap_url": "", "ssl": "off"}',90000000,10000);
INSERT INTO "directoryservice_idmap_domain" VALUES(5,'DS_TYPE_DEFAULT_DOMAIN',NULL,NULL,'tdb','',100000000,90000001);
CREATE TABLE "directoryservice_kerberoskeytab" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	keytab_file TEXT NOT NULL,
	keytab_name VARCHAR(120) NOT NULL,
	CONSTRAINT uq_directoryservice_kerberoskeytab_keytab_name UNIQUE (keytab_name)
);
CREATE TABLE "directoryservice_kerberosrealm" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "krb_realm" varchar(120) NOT NULL, "krb_kdc" varchar(120) NOT NULL, "krb_admin_server" varchar(120) NOT NULL, "krb_kpasswd_server" varchar(120) NOT NULL);
CREATE TABLE "directoryservice_kerberossettings" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "ks_appdefaults_aux" text NOT NULL, "ks_libdefaults_aux" text NOT NULL);
INSERT INTO "directoryservice_kerberossettings" VALUES(1,'','');
CREATE TABLE "directoryservice_ldap" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	ldap_hostname VARCHAR(120) NOT NULL,
	ldap_basedn VARCHAR(120) NOT NULL,
	ldap_binddn VARCHAR(256) NOT NULL,
	ldap_bindpw VARCHAR(120) NOT NULL,
	ldap_anonbind BOOLEAN NOT NULL,
	ldap_ssl VARCHAR(120) NOT NULL,
	ldap_timeout INTEGER NOT NULL,
	ldap_dns_timeout INTEGER NOT NULL,
	ldap_has_samba_schema BOOLEAN NOT NULL,
	ldap_auxiliary_parameters TEXT NOT NULL,
	ldap_schema VARCHAR(120) NOT NULL,
	ldap_enable BOOLEAN NOT NULL,
	ldap_certificate_id INTEGER,
	ldap_kerberos_realm_id INTEGER,
	ldap_kerberos_principal VARCHAR(255) NOT NULL,
	ldap_disable_freenas_cache BOOLEAN NOT NULL,
	ldap_validate_certificates BOOLEAN NOT NULL, ldap_base_user VARCHAR(256), ldap_base_group VARCHAR(256), ldap_base_netgroup VARCHAR(256), ldap_user_object_class VARCHAR(256), ldap_user_name VARCHAR(256), ldap_user_uid VARCHAR(256), ldap_user_gid VARCHAR(256), ldap_user_gecos VARCHAR(256), ldap_user_home_directory VARCHAR(256), ldap_user_shell VARCHAR(256), ldap_shadow_object_class VARCHAR(256), ldap_shadow_last_change VARCHAR(256), ldap_shadow_min VARCHAR(256), ldap_shadow_max VARCHAR(256), ldap_shadow_warning VARCHAR(256), ldap_shadow_inactive VARCHAR(256), ldap_shadow_expire VARCHAR(256), ldap_group_object_class VARCHAR(256), ldap_group_gid VARCHAR(256), ldap_group_member VARCHAR(256), ldap_netgroup_object_class VARCHAR(256), ldap_netgroup_member VARCHAR(256), ldap_netgroup_triple VARCHAR(256), ldap_server_type VARCHAR(256),
	FOREIGN KEY(ldap_kerberos_realm_id) REFERENCES directoryservice_kerberosrealm (id),
	FOREIGN KEY(ldap_certificate_id) REFERENCES system_certificate (id)
);
INSERT INTO "directoryservice_ldap" VALUES(1,'','','','',0,'off',10,10,0,'','rfc2307',0,NULL,NULL,'',0,1,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL);
CREATE TABLE "enclosure_label" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	encid VARCHAR(200) NOT NULL,
	label VARCHAR(200) NOT NULL,
	CONSTRAINT uq_truenas_enclosurelabel_encid UNIQUE (encid)
);
CREATE TABLE filesystem_acltemplate (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	acltemplate_name VARCHAR(120) NOT NULL,
	acltemplate_acltype VARCHAR(255) NOT NULL,
	acltemplate_acl TEXT NOT NULL,
	acltemplate_builtin BOOLEAN NOT NULL, acltemplate_comment TEXT DEFAULT '' NOT NULL,
	CONSTRAINT uq_filesystem_acltemplate_acltemplate_name UNIQUE (acltemplate_name)
);
INSERT INTO "filesystem_acltemplate" VALUES(1,'NFS4_OPEN','NFS4','[{"tag": "owner@", "id": null, "perms": {"BASIC": "FULL_CONTROL"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}, {"tag": "group@", "id": null, "perms": {"BASIC": "FULL_CONTROL"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}, {"tag": "everyone@", "id": null, "perms": {"BASIC": "MODIFY"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}]',1,'Template that grants full control to owner@, group@, and everyone@ special entries.');
INSERT INTO "filesystem_acltemplate" VALUES(2,'NFS4_RESTRICTED','NFS4','[{"tag": "owner@", "id": null, "perms": {"BASIC": "FULL_CONTROL"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}, {"tag": "group@", "id": null, "perms": {"BASIC": "MODIFY"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}]',1,'Template that omits access for the everyone@ special entry. The template may optionally include the special-purpose ''builtin_users'' and ''builtin_administrators'' groups as well as Domain Users and Domain Admins groups in Active Directory environments.');
INSERT INTO "filesystem_acltemplate" VALUES(3,'NFS4_HOME','NFS4','[{"tag": "owner@", "id": null, "perms": {"BASIC": "FULL_CONTROL"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}, {"tag": "group@", "id": null, "perms": {"BASIC": "MODIFY"}, "flags": {"BASIC": "NOINHERIT"}, "type": "ALLOW"}, {"tag": "everyone@", "id": null, "perms": {"BASIC": "TRAVERSE"}, "flags": {"BASIC": "NOINHERIT"}, "type": "ALLOW"}]',1,'Template for special Samba homes share that only grants read and write access to the home share''s owner.');
INSERT INTO "filesystem_acltemplate" VALUES(4,'NFS4_DOMAIN_HOME','NFS4','[{"tag": "owner@", "id": null, "perms": {"BASIC": "FULL_CONTROL"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}, {"tag": "group@", "id": null, "perms": {"BASIC": "MODIFY"}, "flags": {"DIRECTORY_INHERIT": true, "INHERIT_ONLY": true, "NO_PROPAGATE_INHERIT": true}, "type": "ALLOW"}, {"tag": "everyone@", "id": null, "perms": {"BASIC": "TRAVERSE"}, "flags": {"BASIC": "NOINHERIT"}, "type": "ALLOW"}]',1,'Template for special Samba homes share in Active Directory (AD) domains. This is differentiated from non-AD homes share in that the entries are optimized to handle the case where the share''s connectpath auto-expands to contain user''s domain and name.');
INSERT INTO "filesystem_acltemplate" VALUES(5,'POSIX_OPEN','POSIX1E','[{"default": true, "tag": "USER_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "GROUP_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "OTHER", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "USER_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "GROUP_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "OTHER", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}]',1,'Template that grants read, write, and execute permissions to all users.');
INSERT INTO "filesystem_acltemplate" VALUES(6,'POSIX_RESTRICTED','POSIX1E','[{"default": true, "tag": "USER_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "GROUP_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "OTHER", "id": -1, "perms": {"READ": false, "WRITE": false, "EXECUTE": false}}, {"default": false, "tag": "USER_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "GROUP_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "OTHER", "id": -1, "perms": {"READ": false, "WRITE": false, "EXECUTE": false}}]',1,'Template that grants read, write, and execute to owner and group, but not other. The template may optionally include the special-purpose ''builtin_users'' and ''builtin_administrators'' groups as well as Domain Users and Domain Admins groups in Active Directory environments.');
INSERT INTO "filesystem_acltemplate" VALUES(7,'POSIX_HOME','POSIX1E','[{"default": true, "tag": "USER_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "GROUP_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "OTHER", "id": -1, "perms": {"READ": false, "WRITE": false, "EXECUTE": false}}, {"default": false, "tag": "USER_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "GROUP_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "OTHER", "id": -1, "perms": {"READ": true, "WRITE": false, "EXECUTE": true}}]',1,'Template for special Samba homes share that only grants read and write access to the home share''s owner.');
INSERT INTO "filesystem_acltemplate" VALUES(8,'NFS4_ADMIN','NFS4','[{"tag": "owner@", "id": null, "perms": {"BASIC": "FULL_CONTROL"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}, {"tag": "group@", "id": null, "perms": {"BASIC": "TRAVERSE"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}, {"tag": "GROUP", "id": 544, "perms": {"BASIC": "FULL_CONTROL"}, "flags": {"BASIC": "INHERIT"}, "type": "ALLOW"}]',1,'Template restricting access to local and domain administrators.');
INSERT INTO "filesystem_acltemplate" VALUES(9,'POSIX_ADMIN','POSIX1E','[{"default": true, "tag": "USER_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "GROUP_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "MASK", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": true, "tag": "OTHER", "id": -1, "perms": {"READ": false, "WRITE": false, "EXECUTE": false}}, {"default": true, "tag": "GROUP", "id": 544, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "USER_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "GROUP_OBJ", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "MASK", "id": -1, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}, {"default": false, "tag": "OTHER", "id": -1, "perms": {"READ": true, "WRITE": false, "EXECUTE": true}}, {"default": false, "tag": "GROUP", "id": 544, "perms": {"READ": true, "WRITE": true, "EXECUTE": true}}]',1,'Template restricting access to local and domain administrators.');
CREATE TABLE "network_alias" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	alias_interface_id INTEGER NOT NULL,
	alias_address VARCHAR(45) NOT NULL,
	alias_version INTEGER NOT NULL,
	alias_netmask INTEGER NOT NULL,
	alias_address_b VARCHAR(45) NOT NULL,
	alias_vip VARCHAR(45) NOT NULL,
	CONSTRAINT fk_network_alias_alias_interface_id_network_interfaces FOREIGN KEY(alias_interface_id) REFERENCES network_interfaces (id) ON DELETE CASCADE
);
CREATE TABLE "network_bridge" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	members TEXT NOT NULL,
	interface_id INTEGER NOT NULL, stp BOOLEAN DEFAULT '1' NOT NULL, enable_learning BOOLEAN DEFAULT '1' NOT NULL,
	CONSTRAINT fk_network_bridge_interface_id_network_interfaces FOREIGN KEY(interface_id) REFERENCES network_interfaces (id) ON DELETE CASCADE
);
CREATE TABLE "network_globalconfiguration" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	gc_hostname VARCHAR(120) NOT NULL,
	gc_hostname_b VARCHAR(120),
	gc_domain VARCHAR(120) NOT NULL,
	gc_ipv4gateway VARCHAR(42) NOT NULL,
	gc_ipv6gateway VARCHAR(45) NOT NULL,
	gc_nameserver1 VARCHAR(45) NOT NULL,
	gc_nameserver2 VARCHAR(45) NOT NULL,
	gc_nameserver3 VARCHAR(45) NOT NULL,
	gc_httpproxy VARCHAR(255) NOT NULL,
	gc_hosts TEXT NOT NULL,
	gc_domains TEXT NOT NULL,
	gc_hostname_virtual VARCHAR(120),
	gc_service_announcement TEXT NOT NULL,
	gc_activity TEXT NOT NULL
);
INSERT INTO "network_globalconfiguration" VALUES(1,'truenas','truenas-b','local','','','','','','','','',NULL,'{"mdns": true, "wsd": true, "netbios": true}','{"type": "DENY", "activities": []}');
CREATE TABLE network_interface_link_address (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	interface VARCHAR(300) NOT NULL,
	link_address VARCHAR(17),
	link_address_b VARCHAR(17)
);
CREATE TABLE "network_interfaces" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	int_interface VARCHAR(300) NOT NULL,
	int_name VARCHAR(120) NOT NULL,
	int_dhcp BOOLEAN NOT NULL,
	int_ipv6auto BOOLEAN NOT NULL,
	int_vip VARCHAR(42),
	int_vhid INTEGER,
	int_critical BOOLEAN NOT NULL,
	int_group INTEGER,
	int_mtu INTEGER,
	int_address VARCHAR(45) DEFAULT ('') NOT NULL,
	int_address_b VARCHAR(45) DEFAULT ('') NOT NULL,
	int_netmask INTEGER DEFAULT ('') NOT NULL,
	int_version INTEGER DEFAULT ('') NOT NULL,
	CONSTRAINT uq_network_interfaces_int_interface UNIQUE (int_interface)
);
CREATE TABLE "network_lagginterface" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	lagg_interface_id INTEGER NOT NULL,
	lagg_protocol VARCHAR(120) NOT NULL,
	lagg_lacpdu_rate VARCHAR(4),
	lagg_xmit_hash_policy VARCHAR(8),
	CONSTRAINT fk_network_lagginterface_lagg_interface_id_network_interfaces FOREIGN KEY(lagg_interface_id) REFERENCES network_interfaces (id) ON DELETE CASCADE
);
CREATE TABLE "network_lagginterfacemembers" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	lagg_ordernum INTEGER NOT NULL,
	lagg_physnic VARCHAR(120) NOT NULL,
	lagg_interfacegroup_id INTEGER NOT NULL,
	CONSTRAINT fk_network_lagginterfacemembers_lagg_interfacegroup_id_network_lagginterface FOREIGN KEY(lagg_interfacegroup_id) REFERENCES network_lagginterface (id) ON DELETE CASCADE,
	CONSTRAINT uq_network_lagginterfacemembers_lagg_physnic UNIQUE (lagg_physnic)
);
CREATE TABLE "network_staticroute" ("id" INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, "sr_destination" varchar(120) NOT NULL, "sr_gateway" varchar(42) NOT NULL, "sr_description" varchar(120) NOT NULL);
CREATE TABLE "network_vlan" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "vlan_vint" varchar(120) NOT NULL, "vlan_pint" varchar(300) NOT NULL, "vlan_tag" integer unsigned NOT NULL, "vlan_description" varchar(120) NOT NULL, "vlan_pcp" integer unsigned NULL);
CREATE TABLE rdma_interface (
	id INTEGER NOT NULL,
	rdmaif_node VARCHAR(120) NOT NULL,
	rdmaif_ifname VARCHAR(120) NOT NULL,
	rdmaif_address VARCHAR(45) NOT NULL,
	rdmaif_prefixlen INTEGER NOT NULL,
	rdmaif_mtu INTEGER NOT NULL,
	CONSTRAINT pk_rdma_interface PRIMARY KEY (id),
	CONSTRAINT uq_rdma_interface_rdmaif_node UNIQUE (rdmaif_node, rdmaif_ifname)
);
CREATE TABLE reporting (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	tier0_days INTEGER NOT NULL,
	tier1_days INTEGER NOT NULL,
	tier1_update_interval INTEGER NOT NULL
);
CREATE TABLE "reporting_exporters" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	enabled BOOLEAN NOT NULL,
	name VARCHAR NOT NULL,
	attributes TEXT NOT NULL
);
CREATE TABLE "services_catalog" (
	label VARCHAR(255) NOT NULL,
	preferred_trains TEXT DEFAULT '["charts"]' NOT NULL,
	CONSTRAINT pk_services_catalog PRIMARY KEY (label),
	CONSTRAINT uq_services_catalog_label UNIQUE (label)
);
INSERT INTO "services_catalog" VALUES('TRUENAS','["stable"]');
CREATE TABLE "services_cifs" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	cifs_srv_netbiosname VARCHAR(120) NOT NULL,
	cifs_srv_netbiosalias VARCHAR(120),
	cifs_srv_workgroup VARCHAR(120) NOT NULL,
	cifs_srv_description VARCHAR(120) NOT NULL,
	cifs_srv_unixcharset VARCHAR(120) NOT NULL,
	cifs_srv_syslog BOOLEAN NOT NULL,
	cifs_srv_localmaster BOOLEAN NOT NULL,
	cifs_srv_guest VARCHAR(120) NOT NULL,
	cifs_srv_filemask VARCHAR(120) NOT NULL,
	cifs_srv_dirmask VARCHAR(120) NOT NULL,
	cifs_srv_smb_options TEXT NOT NULL,
	cifs_srv_bindip VARCHAR(250) NOT NULL,
	"cifs_SID" VARCHAR(120),
	cifs_srv_ntlmv1_auth BOOLEAN NOT NULL,
	cifs_srv_enable_smb1 BOOLEAN NOT NULL,
	cifs_srv_admin_group VARCHAR(120),
	cifs_srv_aapl_extensions BOOLEAN NOT NULL,
	cifs_srv_secrets TEXT,
	cifs_srv_multichannel BOOLEAN NOT NULL,
	cifs_srv_encryption VARCHAR(120),
	cifs_srv_debug BOOLEAN DEFAULT '0' NOT NULL
);
INSERT INTO "services_cifs" VALUES(1,'truenas',NULL,'WORKGROUP','TrueNAS Server','UTF-8',0,1,'nobody','','','','',NULL,0,0,NULL,0,NULL,0,NULL,0);
CREATE TABLE services_docker (
	id INTEGER NOT NULL,
	pool VARCHAR(255), enable_image_updates BOOLEAN DEFAULT '1' NOT NULL, nvidia BOOLEAN DEFAULT '0' NOT NULL, address_pools TEXT DEFAULT '[{"base": "172.17.0.0/12", "size": 24}]' NOT NULL, cidr_v6 VARCHAR DEFAULT 'fdd0::/64' NOT NULL,
	CONSTRAINT pk_services_docker PRIMARY KEY (id)
);
CREATE TABLE services_fc_host (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	fc_host_alias VARCHAR(32) NOT NULL,
	fc_host_wwpn VARCHAR(20),
	fc_host_wwpn_b VARCHAR(20),
	fc_host_npiv INTEGER NOT NULL,
	CONSTRAINT uq_services_fc_host_fc_host_alias UNIQUE (fc_host_alias),
	CONSTRAINT uq_services_fc_host_fc_host_wwpn UNIQUE (fc_host_wwpn),
	CONSTRAINT uq_services_fc_host_fc_host_wwpn_b UNIQUE (fc_host_wwpn_b)
);
CREATE TABLE "services_fibrechanneltotarget" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	fc_port VARCHAR(10) NOT NULL,
	fc_target_id INTEGER,
	CONSTRAINT fk_services_fibrechanneltotarget_fc_target_id_services_iscsitarget FOREIGN KEY(fc_target_id) REFERENCES services_iscsitarget (id)
);
CREATE TABLE "services_ftp" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	ftp_port INTEGER NOT NULL,
	ftp_clients INTEGER NOT NULL,
	ftp_ipconnections INTEGER NOT NULL,
	ftp_loginattempt INTEGER NOT NULL,
	ftp_timeout INTEGER NOT NULL,
	ftp_onlyanonymous BOOLEAN NOT NULL,
	ftp_anonpath VARCHAR(255),
	ftp_onlylocal BOOLEAN NOT NULL,
	ftp_banner TEXT NOT NULL,
	ftp_filemask VARCHAR(3) NOT NULL,
	ftp_dirmask VARCHAR(3) NOT NULL,
	ftp_fxp BOOLEAN NOT NULL,
	ftp_resume BOOLEAN NOT NULL,
	ftp_defaultroot BOOLEAN NOT NULL,
	ftp_ident BOOLEAN NOT NULL,
	ftp_reversedns BOOLEAN NOT NULL,
	ftp_masqaddress VARCHAR(120) NOT NULL,
	ftp_passiveportsmin INTEGER NOT NULL,
	ftp_passiveportsmax INTEGER NOT NULL,
	ftp_localuserbw INTEGER NOT NULL,
	ftp_localuserdlbw INTEGER NOT NULL,
	ftp_anonuserbw INTEGER NOT NULL,
	ftp_anonuserdlbw INTEGER NOT NULL,
	ftp_tls BOOLEAN NOT NULL,
	ftp_tls_policy VARCHAR(120) NOT NULL,
	ftp_tls_opt_allow_client_renegotiations BOOLEAN NOT NULL,
	ftp_tls_opt_allow_dot_login BOOLEAN NOT NULL,
	ftp_tls_opt_allow_per_user BOOLEAN NOT NULL,
	ftp_tls_opt_common_name_required BOOLEAN NOT NULL,
	ftp_tls_opt_enable_diags BOOLEAN NOT NULL,
	ftp_tls_opt_export_cert_data BOOLEAN NOT NULL,
	ftp_tls_opt_no_empty_fragments BOOLEAN NOT NULL,
	ftp_tls_opt_no_session_reuse_required BOOLEAN NOT NULL,
	ftp_tls_opt_stdenvvars BOOLEAN NOT NULL,
	ftp_tls_opt_dns_name_required BOOLEAN NOT NULL,
	ftp_tls_opt_ip_address_required BOOLEAN NOT NULL,
	ftp_ssltls_certificate_id INTEGER,
	ftp_options TEXT NOT NULL,
	ftp_timeout_notransfer INTEGER NOT NULL,
	FOREIGN KEY(ftp_ssltls_certificate_id) REFERENCES system_certificate (id)
);
INSERT INTO "services_ftp" VALUES(1,21,5,2,1,600,0,NULL,0,'','077','022',0,0,1,0,0,'',0,0,0,0,0,0,0,'on',0,0,0,0,0,0,0,0,0,0,0,NULL,'',300);
CREATE TABLE "services_iscsitarget" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	iscsi_target_name VARCHAR(120) NOT NULL,
	iscsi_target_alias VARCHAR(120),
	iscsi_target_mode VARCHAR(20) NOT NULL,
	iscsi_target_auth_networks TEXT DEFAULT '[]' NOT NULL,
	iscsi_target_rel_tgt_id INTEGER NOT NULL, iscsi_target_iscsi_parameters TEXT,
	CONSTRAINT uq_services_iscsitarget_iscsi_target_rel_tgt_id UNIQUE (iscsi_target_rel_tgt_id),
	CONSTRAINT uq_services_iscsitarget_iscsi_target_name UNIQUE (iscsi_target_name),
	CONSTRAINT uq_services_iscsitarget_iscsi_target_alias UNIQUE (iscsi_target_alias)
);
CREATE TABLE "services_iscsitargetauthcredential" ("id" INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, "iscsi_target_auth_tag" integer NOT NULL, "iscsi_target_auth_user" varchar(120) NOT NULL, "iscsi_target_auth_secret" varchar(120) NOT NULL, "iscsi_target_auth_peeruser" varchar(120) NOT NULL, "iscsi_target_auth_peersecret" varchar(120) NOT NULL, iscsi_target_auth_discovery_auth VARCHAR(20) DEFAULT 'NONE' NOT NULL);
CREATE TABLE "services_iscsitargetauthorizedinitiator" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	iscsi_target_initiator_initiators TEXT NOT NULL,
	iscsi_target_initiator_comment VARCHAR(120) NOT NULL
);
CREATE TABLE "services_iscsitargetextent" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	iscsi_target_extent_name VARCHAR(120) NOT NULL,
	iscsi_target_extent_serial VARCHAR(16) NOT NULL,
	iscsi_target_extent_type VARCHAR(120) NOT NULL,
	iscsi_target_extent_path VARCHAR(120) NOT NULL,
	iscsi_target_extent_filesize VARCHAR(120) NOT NULL,
	iscsi_target_extent_blocksize INTEGER NOT NULL,
	iscsi_target_extent_pblocksize BOOLEAN NOT NULL,
	iscsi_target_extent_avail_threshold INTEGER,
	iscsi_target_extent_comment VARCHAR(120) NOT NULL,
	iscsi_target_extent_naa VARCHAR(34) NOT NULL,
	iscsi_target_extent_insecure_tpc BOOLEAN NOT NULL,
	iscsi_target_extent_xen BOOLEAN NOT NULL,
	iscsi_target_extent_rpm VARCHAR(20) NOT NULL,
	iscsi_target_extent_ro BOOLEAN NOT NULL,
	iscsi_target_extent_enabled BOOLEAN NOT NULL,
	iscsi_target_extent_vendor TEXT,
	CONSTRAINT uq_services_iscsitargetextent_iscsi_target_extent_name UNIQUE (iscsi_target_extent_name),
	CONSTRAINT uq_services_iscsitargetextent_iscsi_target_extent_naa UNIQUE (iscsi_target_extent_naa)
);
CREATE TABLE "services_iscsitargetglobalconfiguration" ("id" INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, "iscsi_basename" varchar(120) NOT NULL, "iscsi_isns_servers" TEXT NOT NULL, "iscsi_pool_avail_threshold" INTEGER, "iscsi_alua" bool NOT NULL, iscsi_listen_port INTEGER DEFAULT '3260' NOT NULL, iscsi_iser BOOLEAN DEFAULT '0' NOT NULL);
INSERT INTO "services_iscsitargetglobalconfiguration" VALUES(1,'iqn.2005-10.org.freenas.ctl','',NULL,0,3260,0);
CREATE TABLE "services_iscsitargetgroups" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	iscsi_target_id INTEGER NOT NULL,
	iscsi_target_portalgroup_id INTEGER NOT NULL,
	iscsi_target_initiatorgroup_id INTEGER,
	iscsi_target_authtype VARCHAR(120) NOT NULL,
	iscsi_target_authgroup INTEGER,
	iscsi_target_initialdigest VARCHAR(120) NOT NULL,
	CONSTRAINT fk_services_iscsitargetgroups_iscsi_target_initiatorgroup_id_services_iscsitargetauthorizedinitiator FOREIGN KEY(iscsi_target_initiatorgroup_id) REFERENCES services_iscsitargetauthorizedinitiator (id) ON DELETE SET NULL,
	CONSTRAINT fk_services_iscsitargetgroups_iscsi_target_id_services_iscsitarget FOREIGN KEY(iscsi_target_id) REFERENCES services_iscsitarget (id),
	CONSTRAINT fk_services_iscsitargetgroups_iscsi_target_portalgroup_id_services_iscsitargetportal FOREIGN KEY(iscsi_target_portalgroup_id) REFERENCES services_iscsitargetportal (id)
);
CREATE TABLE "services_iscsitargetportal" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	iscsi_target_portal_tag INTEGER NOT NULL,
	iscsi_target_portal_comment VARCHAR(120) NOT NULL
);
CREATE TABLE "services_iscsitargetportalip" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	iscsi_target_portalip_portal_id INTEGER NOT NULL,
	iscsi_target_portalip_ip CHAR(15) NOT NULL,
	CONSTRAINT fk_services_iscsitargetportalip_iscsi_target_portalip_portal_id_services_iscsitargetportal FOREIGN KEY(iscsi_target_portalip_portal_id) REFERENCES services_iscsitargetportal (id)
);
CREATE TABLE "services_iscsitargettoextent" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "iscsi_extent_id" integer NOT NULL REFERENCES "services_iscsitargetextent" ("id"), "iscsi_target_id" integer NOT NULL REFERENCES "services_iscsitarget" ("id"), "iscsi_lunid" integer NOT NULL);
CREATE TABLE "services_kubernetes" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	pool VARCHAR(255)
);
CREATE TABLE "services_nfs" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	nfs_srv_servers INTEGER,
	nfs_srv_allow_nonroot BOOLEAN NOT NULL,
	nfs_srv_v4_krb BOOLEAN NOT NULL,
	nfs_srv_mountd_port SMALLINT,
	nfs_srv_rpcstatd_port SMALLINT,
	nfs_srv_rpclockd_port SMALLINT,
	nfs_srv_16 BOOLEAN NOT NULL,
	nfs_srv_mountd_log BOOLEAN NOT NULL,
	nfs_srv_statd_lockd_log BOOLEAN NOT NULL,
	nfs_srv_bindip VARCHAR(250) NOT NULL,
	nfs_srv_v4_domain VARCHAR(120) NOT NULL,
	nfs_srv_protocols TEXT DEFAULT '["NFSV3", "NFSV4"]' NOT NULL,
	nfs_srv_rdma BOOLEAN DEFAULT '0' NOT NULL
);
INSERT INTO "services_nfs" VALUES(1,NULL,1,0,892,662,4045,0,0,0,'','','["NFSV3", "NFSV4"]',0);
CREATE TABLE "services_services" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "srv_service" varchar(120) NOT NULL, "srv_enable" bool NOT NULL);
INSERT INTO "services_services" VALUES(4,'cifs',0);
INSERT INTO "services_services" VALUES(6,'ftp',0);
INSERT INTO "services_services" VALUES(7,'iscsitarget',0);
INSERT INTO "services_services" VALUES(9,'nfs',0);
INSERT INTO "services_services" VALUES(10,'snmp',0);
INSERT INTO "services_services" VALUES(11,'ssh',0);
INSERT INTO "services_services" VALUES(14,'ups',0);
INSERT INTO "services_services" VALUES(18,'smartd',1);
CREATE TABLE "services_smart" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "smart_interval" integer NOT NULL, "smart_powermode" varchar(60) NOT NULL, "smart_difference" integer NOT NULL, "smart_informational" integer NOT NULL, "smart_critical" integer NOT NULL);
INSERT INTO "services_smart" VALUES(1,30,'never',0,0,0);
CREATE TABLE "services_snmp" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	snmp_location VARCHAR(255) NOT NULL,
	snmp_contact VARCHAR(120) NOT NULL,
	snmp_traps BOOLEAN NOT NULL,
	snmp_v3 BOOLEAN NOT NULL,
	snmp_community VARCHAR(120) NOT NULL,
	snmp_v3_username VARCHAR(20) NOT NULL,
	snmp_v3_authtype VARCHAR(3) NOT NULL,
	snmp_v3_password VARCHAR(50) NOT NULL,
	snmp_v3_privproto VARCHAR(3),
	snmp_v3_privpassphrase VARCHAR(100),
	snmp_options TEXT NOT NULL,
	snmp_loglevel INTEGER NOT NULL,
	snmp_zilstat BOOLEAN NOT NULL
);
INSERT INTO "services_snmp" VALUES(1,'','',0,0,'public','','SHA','UzDWcGLrqy66aop40YX9SqQi0wEJBHhKU/bFB1T5wi6HrhFXS1doZQ==',NULL,NULL,'',3,0);
CREATE TABLE "services_ssh" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	ssh_bindiface VARCHAR(350) NOT NULL,
	ssh_tcpport INTEGER NOT NULL,
	ssh_passwordauth BOOLEAN NOT NULL,
	ssh_kerberosauth BOOLEAN NOT NULL,
	ssh_tcpfwd BOOLEAN NOT NULL,
	ssh_compression BOOLEAN NOT NULL,
	ssh_privatekey TEXT NOT NULL,
	ssh_sftp_log_level VARCHAR(20) NOT NULL,
	ssh_sftp_log_facility VARCHAR(20) NOT NULL,
	ssh_host_dsa_key TEXT,
	ssh_host_dsa_key_pub TEXT,
	ssh_host_dsa_key_cert_pub TEXT,
	ssh_host_ecdsa_key TEXT,
	ssh_host_ecdsa_key_pub TEXT,
	ssh_host_ecdsa_key_cert_pub TEXT,
	ssh_host_ed25519_key_pub TEXT,
	ssh_host_ed25519_key TEXT,
	ssh_host_ed25519_key_cert_pub TEXT,
	ssh_host_key TEXT,
	ssh_host_key_pub TEXT,
	ssh_host_rsa_key TEXT,
	ssh_host_rsa_key_pub TEXT,
	ssh_host_rsa_key_cert_pub TEXT,
	ssh_options TEXT NOT NULL,
	ssh_weak_ciphers TEXT NOT NULL,
	ssh_password_login_groups TEXT DEFAULT '[]' NOT NULL
);
INSERT INTO "services_ssh" VALUES(1,'',22,1,0,0,0,'JXCNl6zAosOqc5IMvvuEl+rLcx7S3m3LVGTEQJk6MGmVFVzY/fd69w==','','',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'','["AES128-CBC", "NONE"]','[]');
CREATE TABLE "services_ups" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	ups_mode VARCHAR(6) NOT NULL,
	ups_identifier VARCHAR(120) NOT NULL,
	ups_remotehost VARCHAR(50) NOT NULL,
	ups_remoteport INTEGER NOT NULL,
	ups_driver VARCHAR(120) NOT NULL,
	ups_port VARCHAR(120) NOT NULL,
	ups_options TEXT NOT NULL,
	ups_optionsupsd TEXT NOT NULL,
	ups_description VARCHAR(120) NOT NULL,
	ups_shutdown VARCHAR(120) NOT NULL,
	ups_shutdowntimer INTEGER NOT NULL,
	ups_monuser VARCHAR(50) NOT NULL,
	ups_monpwd VARCHAR(30) NOT NULL,
	ups_extrausers TEXT NOT NULL,
	ups_rmonitor BOOLEAN NOT NULL,
	ups_powerdown BOOLEAN NOT NULL,
	ups_nocommwarntime INTEGER,
	ups_hostsync INTEGER NOT NULL,
	ups_shutdowncmd VARCHAR(255)
);
INSERT INTO "services_ups" VALUES(1,'master','ups','',3493,'','','','','','batt',30,'upsmon','2aEg5bm5/dRiyzFoHwECzcHz71XdPRm73AyQ9FEU+v0KuyqTjQWQqw==','',0,0,NULL,15,NULL);
CREATE TABLE "sharing_cifs_share" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	cifs_path VARCHAR(255),
	cifs_home BOOLEAN NOT NULL,
	cifs_name VARCHAR(120) NOT NULL,
	cifs_comment VARCHAR(120) NOT NULL,
	cifs_ro BOOLEAN NOT NULL,
	cifs_browsable BOOLEAN NOT NULL,
	cifs_recyclebin BOOLEAN NOT NULL,
	cifs_guestok BOOLEAN NOT NULL,
	cifs_hostsallow TEXT NOT NULL,
	cifs_hostsdeny TEXT NOT NULL,
	cifs_auxsmbconf TEXT NOT NULL,
	cifs_abe BOOLEAN NOT NULL,
	cifs_timemachine BOOLEAN NOT NULL,
	cifs_vuid VARCHAR(36) NOT NULL,
	cifs_shadowcopy BOOLEAN NOT NULL,
	cifs_enabled BOOLEAN NOT NULL,
	cifs_share_acl TEXT NOT NULL,
	cifs_fsrvp BOOLEAN NOT NULL,
	cifs_purpose VARCHAR(255) NOT NULL,
	cifs_acl BOOLEAN NOT NULL,
	cifs_aapl_name_mangling BOOLEAN NOT NULL,
	cifs_path_suffix VARCHAR(255) NOT NULL,
	cifs_streams BOOLEAN NOT NULL,
	cifs_durablehandle BOOLEAN NOT NULL,
	cifs_timemachine_quota INTEGER NOT NULL,
	cifs_afp BOOLEAN NOT NULL,
	cifs_audit TEXT NOT NULL
);
CREATE TABLE "sharing_nfs_share" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	nfs_comment VARCHAR(120) NOT NULL,
	nfs_network TEXT NOT NULL,
	nfs_hosts TEXT NOT NULL,
	nfs_ro BOOLEAN NOT NULL,
	nfs_maproot_user VARCHAR(120),
	nfs_maproot_group VARCHAR(120),
	nfs_mapall_user VARCHAR(120),
	nfs_mapall_group VARCHAR(120),
	nfs_security VARCHAR(200) NOT NULL,
	nfs_enabled BOOLEAN NOT NULL,
	nfs_aliases TEXT NOT NULL,
	nfs_path TEXT NOT NULL
, nfs_expose_snapshots BOOLEAN DEFAULT '0' NOT NULL);
CREATE TABLE "storage_disk" (
	disk_identifier VARCHAR(42) NOT NULL,
	disk_name VARCHAR(120) NOT NULL,
	disk_subsystem VARCHAR(10) NOT NULL,
	disk_number INTEGER NOT NULL,
	disk_serial VARCHAR(30) NOT NULL,
	disk_size VARCHAR(20) NOT NULL,
	disk_description VARCHAR(120) NOT NULL,
	disk_transfermode VARCHAR(120) NOT NULL,
	disk_hddstandby VARCHAR(120) NOT NULL,
	disk_advpowermgmt VARCHAR(120) NOT NULL,
	disk_togglesmart BOOLEAN NOT NULL,
	disk_smartoptions VARCHAR(120) NOT NULL,
	disk_expiretime DATETIME,
	disk_passwd TEXT NOT NULL,
	disk_critical INTEGER,
	disk_difference INTEGER,
	disk_informational INTEGER,
	disk_model VARCHAR(200),
	disk_rotationrate INTEGER,
	disk_type VARCHAR(20) NOT NULL,
	disk_enclosure_slot INTEGER,
	disk_kmip_uid VARCHAR(255),
	disk_zfs_guid VARCHAR(20),
	disk_bus VARCHAR(20) DEFAULT 'UNKNOWN' NOT NULL,
	disk_lunid VARCHAR(30),
	CONSTRAINT pk_storage_disk PRIMARY KEY (disk_identifier)
);
CREATE TABLE storage_encrypteddataset (
	id integer NOT NULL PRIMARY KEY AUTOINCREMENT,
	name VARCHAR(255) NOT NULL,
	encryption_key TEXT, kmip_uid VARCHAR(255)
);
CREATE TABLE storage_jbof (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	jbof_description VARCHAR(120),
	jbof_index INTEGER NOT NULL,
	jbof_uuid TEXT NOT NULL,
	jbof_mgmt_ip1 VARCHAR(45) NOT NULL,
	jbof_mgmt_ip2 VARCHAR(45) NOT NULL,
	jbof_mgmt_username VARCHAR(120) NOT NULL,
	jbof_mgmt_password TEXT NOT NULL,
	CONSTRAINT uq_storage_jbof_jbof_index UNIQUE (jbof_index),
	CONSTRAINT uq_storage_jbof_jbof_uuid UNIQUE (jbof_uuid)
);
CREATE TABLE "storage_replication" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	repl_target_dataset VARCHAR(120) NOT NULL,
	repl_recursive BOOLEAN NOT NULL,
	repl_compression VARCHAR(120),
	repl_speed_limit INTEGER,
	repl_schedule_begin TIME,
	repl_schedule_end TIME,
	repl_enabled BOOLEAN NOT NULL,
	repl_direction VARCHAR(120) NOT NULL,
	repl_transport VARCHAR(120) NOT NULL,
	repl_ssh_credentials_id INTEGER,
	repl_netcat_active_side VARCHAR(120),
	repl_netcat_active_side_port_min INTEGER,
	repl_netcat_active_side_port_max INTEGER,
	repl_source_datasets TEXT NOT NULL,
	repl_exclude TEXT NOT NULL,
	repl_naming_schema TEXT NOT NULL,
	repl_auto BOOLEAN NOT NULL,
	repl_schedule_minute VARCHAR(100),
	repl_schedule_hour VARCHAR(100),
	repl_schedule_daymonth VARCHAR(100),
	repl_schedule_month VARCHAR(100),
	repl_schedule_dayweek VARCHAR(100),
	repl_only_matching_schedule BOOLEAN NOT NULL,
	repl_allow_from_scratch BOOLEAN NOT NULL,
	repl_hold_pending_snapshots BOOLEAN NOT NULL,
	repl_retention_policy VARCHAR(120) NOT NULL,
	repl_lifetime_unit VARCHAR(120),
	repl_lifetime_value INTEGER,
	repl_large_block BOOLEAN NOT NULL,
	repl_embed BOOLEAN NOT NULL,
	repl_compressed BOOLEAN NOT NULL,
	repl_retries INTEGER NOT NULL,
	repl_restrict_schedule_minute VARCHAR(100),
	repl_restrict_schedule_hour VARCHAR(100),
	repl_restrict_schedule_daymonth VARCHAR(100),
	repl_restrict_schedule_month VARCHAR(100),
	repl_restrict_schedule_dayweek VARCHAR(100),
	repl_restrict_schedule_begin TIME,
	repl_restrict_schedule_end TIME,
	repl_netcat_active_side_listen_address VARCHAR(120),
	repl_netcat_passive_side_connect_address VARCHAR(120),
	repl_logging_level VARCHAR(120),
	repl_name VARCHAR(120) NOT NULL,
	repl_state TEXT NOT NULL,
	repl_properties BOOLEAN NOT NULL,
	repl_readonly VARCHAR(120) NOT NULL,
	repl_replicate BOOLEAN NOT NULL,
	repl_encryption BOOLEAN NOT NULL,
	repl_encryption_key TEXT,
	repl_encryption_key_format VARCHAR(120),
	repl_encryption_key_location TEXT,
	repl_properties_exclude TEXT NOT NULL,
	repl_properties_override TEXT NOT NULL,
	repl_lifetimes TEXT NOT NULL, repl_name_regex VARCHAR(120), repl_sudo BOOLEAN DEFAULT '0' NOT NULL, repl_encryption_inherit BOOLEAN,
	FOREIGN KEY(repl_ssh_credentials_id) REFERENCES system_keychaincredential (id)
);
CREATE TABLE storage_replication_config (
	id integer NOT NULL PRIMARY KEY AUTOINCREMENT,
	max_parallel_replication_tasks INTEGER
);
CREATE TABLE "storage_replication_repl_periodic_snapshot_tasks" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	replication_id INTEGER NOT NULL,
	task_id INTEGER NOT NULL,
	CONSTRAINT fk_storage_replication_repl_periodic_snapshot_tasks_replication_id_storage_replication FOREIGN KEY(replication_id) REFERENCES storage_replication (id) ON DELETE CASCADE,
	CONSTRAINT fk_storage_replication_repl_periodic_snapshot_tasks_task_id_storage_task FOREIGN KEY(task_id) REFERENCES storage_task (id) ON DELETE CASCADE
);
CREATE TABLE "storage_resilver" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "enabled" bool NOT NULL, "begin" time NOT NULL, "end" time NOT NULL, "weekday" varchar(120) NOT NULL);
INSERT INTO "storage_resilver" VALUES(1,0,'18:00:00','09:00:00','1,2,3,4,5,6,7');
CREATE TABLE "storage_scrub" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	scrub_volume_id INTEGER NOT NULL,
	scrub_threshold INTEGER NOT NULL,
	scrub_description VARCHAR(200) NOT NULL,
	scrub_minute VARCHAR(100) NOT NULL,
	scrub_hour VARCHAR(100) NOT NULL,
	scrub_daymonth VARCHAR(100) NOT NULL,
	scrub_month VARCHAR(100) NOT NULL,
	scrub_dayweek VARCHAR(100) NOT NULL,
	scrub_enabled BOOLEAN NOT NULL,
	CONSTRAINT fk_storage_scrub_scrub_volume_id_storage_volume FOREIGN KEY(scrub_volume_id) REFERENCES storage_volume (id) ON DELETE CASCADE
);
CREATE TABLE "storage_task" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	task_dataset VARCHAR(150) NOT NULL,
	task_recursive BOOLEAN NOT NULL,
	task_lifetime_value INTEGER NOT NULL,
	task_lifetime_unit VARCHAR(120) NOT NULL,
	task_begin TIME NOT NULL,
	task_end TIME NOT NULL,
	task_enabled BOOLEAN NOT NULL,
	task_exclude TEXT NOT NULL,
	task_naming_schema VARCHAR(150) NOT NULL,
	task_minute VARCHAR(100) NOT NULL,
	task_hour VARCHAR(100) NOT NULL,
	task_daymonth VARCHAR(100) NOT NULL,
	task_month VARCHAR(100) NOT NULL,
	task_dayweek VARCHAR(100) NOT NULL,
	task_allow_empty BOOLEAN NOT NULL
);
CREATE TABLE storage_vmwarependingsnapshotdelete (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	vmware TEXT NOT NULL,
	vm_uuid VARCHAR(200) NOT NULL,
	snapshot_name VARCHAR(200) NOT NULL,
	datetime DATETIME NOT NULL
);
CREATE TABLE "storage_vmwareplugin" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "hostname" varchar(200) NOT NULL, "username" varchar(200) NOT NULL, "password" varchar(200) NOT NULL, "filesystem" varchar(200) NOT NULL, "datastore" varchar(200) NOT NULL, state TEXT DEFAULT '{"state": "PENDING"}' NOT NULL);
CREATE TABLE "storage_volume" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	vol_name VARCHAR(120) NOT NULL,
	vol_guid VARCHAR(50) NOT NULL,
	CONSTRAINT uq_storage_volume_vol_name UNIQUE (vol_name)
);
CREATE TABLE "system_acmednsauthenticator" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	name VARCHAR(64) NOT NULL,
	attributes TEXT NOT NULL,
	CONSTRAINT uq_system_acmednsauthenticator_name UNIQUE (name)
);
CREATE TABLE "system_acmeregistration" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	uri VARCHAR(200) NOT NULL,
	directory VARCHAR(200) NOT NULL,
	tos VARCHAR(200) NOT NULL,
	new_account_uri VARCHAR(200) NOT NULL,
	new_nonce_uri VARCHAR(200) NOT NULL,
	new_order_uri VARCHAR(200) NOT NULL,
	revoke_cert_uri VARCHAR(200) NOT NULL,
	CONSTRAINT uq_system_acmeregistration_directory UNIQUE (directory)
);
CREATE TABLE "system_acmeregistrationbody" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	status VARCHAR(10) NOT NULL,
	"key" TEXT NOT NULL,
	acme_id INTEGER NOT NULL,
	FOREIGN KEY(acme_id) REFERENCES system_acmeregistration (id)
);
CREATE TABLE "system_advanced" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	adv_consolemenu BOOLEAN NOT NULL,
	adv_serialconsole BOOLEAN NOT NULL,
	adv_serialport VARCHAR(120) NOT NULL,
	adv_serialspeed VARCHAR(120) NOT NULL,
	adv_powerdaemon BOOLEAN NOT NULL,
	adv_traceback BOOLEAN NOT NULL,
	adv_advancedmode BOOLEAN NOT NULL,
	adv_autotune BOOLEAN NOT NULL,
	adv_debugkernel BOOLEAN NOT NULL,
	adv_uploadcrash BOOLEAN NOT NULL,
	adv_anonstats BOOLEAN NOT NULL,
	adv_anonstats_token TEXT NOT NULL,
	adv_motd TEXT NOT NULL,
	adv_boot_scrub INTEGER NOT NULL,
	adv_fqdn_syslog BOOLEAN NOT NULL,
	adv_sed_user VARCHAR(120) NOT NULL,
	adv_sed_passwd TEXT NOT NULL,
	adv_sysloglevel VARCHAR(120) NOT NULL,
	adv_syslogserver VARCHAR(120) NOT NULL,
	adv_syslog_transport VARCHAR(12) NOT NULL,
	adv_syslog_tls_certificate_id INTEGER,
	adv_kmip_uid VARCHAR(255),
	adv_overprovision INTEGER,
	adv_syslog_tls_certificate_authority_id INTEGER,
	adv_kdump_enabled BOOLEAN NOT NULL,
	adv_isolated_gpu_pci_ids TEXT NOT NULL,
	adv_kernel_extra_options TEXT DEFAULT ('') NOT NULL,
	adv_syslog_audit BOOLEAN NOT NULL, adv_login_banner TEXT DEFAULT '' NOT NULL,
	CONSTRAINT fk_system_advanced_adv_syslog_tls_certificate_authority_id_system_certificateauthority FOREIGN KEY(adv_syslog_tls_certificate_authority_id) REFERENCES system_certificateauthority (id),
	CONSTRAINT fk_system_advanced_adv_syslog_tls_certificate_id_system_certificate FOREIGN KEY(adv_syslog_tls_certificate_id) REFERENCES system_certificate (id)
);
INSERT INTO "system_advanced" VALUES(1,1,0,'ttyS0','9600',0,1,0,0,0,1,1,'','Welcome to TrueNAS',7,0,'user','','F_INFO','','UDP',NULL,NULL,NULL,NULL,0,'[]','',0,'');
CREATE TABLE "system_alert" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	node VARCHAR(100) NOT NULL,
	source TEXT NOT NULL,
	"key" TEXT NOT NULL,
	datetime DATETIME NOT NULL,
	text TEXT NOT NULL,
	args TEXT NOT NULL,
	dismissed BOOLEAN NOT NULL,
	uuid TEXT NOT NULL,
	klass TEXT NOT NULL,
	last_occurrence DATETIME NOT NULL
);
CREATE TABLE "system_alertclasses" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "classes" text NOT NULL);
INSERT INTO "system_alertclasses" VALUES(1,'{}');
CREATE TABLE "system_alertservice" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(120) NOT NULL, "type" varchar(20) NOT NULL, "attributes" text NOT NULL, "enabled" bool NOT NULL, "level" varchar(20) NOT NULL);
INSERT INTO "system_alertservice" VALUES(1,'SNMP Trap','SNMPTrap','{"host": "localhost", "port": 162, "v3": false, "community": "public"}',1,'WARNING');
INSERT INTO "system_alertservice" VALUES(2,'E-Mail','Mail','{"email": ""}',1,'WARNING');
CREATE TABLE system_audit (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	retention INTEGER NOT NULL,
	reservation INTEGER NOT NULL,
	quota INTEGER NOT NULL,
	quota_fill_warning INTEGER NOT NULL,
	quota_fill_critical INTEGER NOT NULL
);
CREATE TABLE "system_certificate" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	cert_type INTEGER NOT NULL,
	cert_name VARCHAR(120) NOT NULL,
	cert_certificate TEXT,
	cert_privatekey TEXT,
	"cert_CSR" TEXT,
	cert_signedby_id INTEGER,
	cert_acme_uri VARCHAR(200),
	cert_domains_authenticators TEXT,
	cert_renew_days INTEGER,
	cert_acme_id INTEGER,
	cert_revoked_date DATETIME, cert_add_to_trusted_store BOOLEAN DEFAULT '0' NOT NULL,
	CONSTRAINT uq_system_certificate_cert_name UNIQUE (cert_name),
	FOREIGN KEY(cert_acme_id) REFERENCES system_acmeregistration (id),
	FOREIGN KEY(cert_signedby_id) REFERENCES system_certificateauthority (id)
);
CREATE TABLE "system_certificateauthority" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	cert_type INTEGER NOT NULL,
	cert_name VARCHAR(120) NOT NULL,
	cert_certificate TEXT,
	cert_privatekey TEXT,
	"cert_CSR" TEXT,
	cert_signedby_id INTEGER,
	cert_revoked_date DATETIME, cert_add_to_trusted_store BOOLEAN DEFAULT '0' NOT NULL,
	CONSTRAINT uq_system_certificateauthority_cert_name UNIQUE (cert_name),
	FOREIGN KEY(cert_signedby_id) REFERENCES system_certificateauthority (id)
);
CREATE TABLE "system_cloudcredentials" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(100) NOT NULL, "provider" varchar(50) NOT NULL, "attributes" text NOT NULL);
CREATE TABLE "system_email" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "em_fromemail" varchar(120) NOT NULL, "em_outgoingserver" varchar(120) NOT NULL, "em_port" integer NOT NULL, "em_security" varchar(120) NOT NULL, "em_smtp" bool NOT NULL, "em_user" varchar(120) NULL, "em_pass" varchar(120) NULL, "em_fromname" varchar(120) NOT NULL, em_oauth TEXT);
INSERT INTO "system_email" VALUES(1,'','',25,'plain',0,NULL,NULL,'',NULL);
CREATE TABLE "system_failover" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	disabled BOOLEAN NOT NULL,
	timeout INTEGER NOT NULL,
	master_node VARCHAR(1) NOT NULL
);
CREATE TABLE system_globalid (
	id INTEGER NOT NULL,
	system_uuid VARCHAR(32) NOT NULL,
	CONSTRAINT pk_system_globalid PRIMARY KEY (id)
);
CREATE TABLE "system_keychaincredential" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(255) NOT NULL, "type" varchar(255) NOT NULL, "attributes" text NOT NULL);
CREATE TABLE "system_keyvalue" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	"key" VARCHAR(255) NOT NULL,
	value TEXT NOT NULL,
	CONSTRAINT uq_system_keyvalue_key UNIQUE ("key")
);
INSERT INTO "system_keyvalue" VALUES(2,'run_migration','true');
CREATE TABLE "system_kmip" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	server VARCHAR(128),
	port SMALLINT NOT NULL,
	certificate_id INTEGER,
	certificate_authority_id INTEGER,
	manage_sed_disks BOOLEAN NOT NULL,
	manage_zfs_keys BOOLEAN NOT NULL,
	enabled BOOLEAN NOT NULL,
	ssl_version VARCHAR(128) DEFAULT 'PROTOCOL_TLSv1_2' NOT NULL,
	CONSTRAINT fk_system_kmip_certificate_authority_id_system_certificateauthority FOREIGN KEY(certificate_authority_id) REFERENCES system_certificateauthority (id),
	CONSTRAINT fk_system_kmip_certificate_id_system_certificate FOREIGN KEY(certificate_id) REFERENCES system_certificate (id)
);
CREATE TABLE "system_migration" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	name VARCHAR(255) NOT NULL,
	CONSTRAINT uq_system_migration_name UNIQUE (name)
);
CREATE TABLE "system_ntpserver" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "ntp_address" varchar(120) NOT NULL, "ntp_burst" bool NOT NULL, "ntp_iburst" bool NOT NULL, "ntp_prefer" bool NOT NULL, "ntp_minpoll" integer NOT NULL, "ntp_maxpoll" integer NOT NULL);
INSERT INTO "system_ntpserver" VALUES(1,'0.freebsd.pool.ntp.org',0,1,0,6,10);
INSERT INTO "system_ntpserver" VALUES(2,'1.freebsd.pool.ntp.org',0,1,0,6,10);
INSERT INTO "system_ntpserver" VALUES(3,'2.freebsd.pool.ntp.org',0,1,0,6,10);
CREATE TABLE system_security (
	id INTEGER NOT NULL,
	enable_fips BOOLEAN DEFAULT '0' NOT NULL, enable_gpos_stig BOOLEAN DEFAULT '0' NOT NULL, min_password_age INTEGER, max_password_age INTEGER, password_complexity_ruleset TEXT, min_password_length INTEGER, password_history_length INTEGER,
	CONSTRAINT pk_system_security PRIMARY KEY (id)
);
CREATE TABLE "system_settings" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	stg_guiaddress TEXT NOT NULL,
	stg_guiv6address TEXT NOT NULL,
	stg_guiport INTEGER NOT NULL,
	stg_guihttpsport INTEGER NOT NULL,
	stg_guihttpsredirect BOOLEAN NOT NULL,
	stg_language VARCHAR(120) NOT NULL,
	stg_kbdmap VARCHAR(120) NOT NULL,
	stg_timezone VARCHAR(120) NOT NULL,
	stg_wizardshown BOOLEAN NOT NULL,
	stg_pwenc_check VARCHAR(100) NOT NULL,
	stg_guicertificate_id INTEGER,
	stg_usage_collection BOOLEAN,
	stg_guihttpsprotocols TEXT NOT NULL,
	stg_guiconsolemsg BOOLEAN NOT NULL,
	stg_guix_frame_options VARCHAR(120) DEFAULT 'SAMEORIGIN' NOT NULL,
	stg_guiallowlist TEXT DEFAULT '[]' NOT NULL,
	stg_ds_auth BOOLEAN DEFAULT '0' NOT NULL,
	FOREIGN KEY(stg_guicertificate_id) REFERENCES system_certificate (id)
);
INSERT INTO "system_settings" VALUES(1,'["0.0.0.0"]','["::"]',80,443,0,'en','us','America/Los_Angeles',0,'xjv9l7WGR1tQUcd0T89hzBLvwT6Jl7ULjrS6/iwwexUCci5d9GN43w==',NULL,NULL,'["TLSv1.2", "TLSv1.3"]',0,'SAMEORIGIN','[]',0);
CREATE TABLE "system_support" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "enabled" bool NULL, "name" varchar(200) NOT NULL, "title" varchar(200) NOT NULL, "email" varchar(200) NOT NULL, "phone" varchar(200) NOT NULL, "secondary_name" varchar(200) NOT NULL, "secondary_title" varchar(200) NOT NULL, "secondary_email" varchar(200) NOT NULL, "secondary_phone" varchar(200) NOT NULL);
INSERT INTO "system_support" VALUES(1,NULL,'','','','','','','','');
CREATE TABLE "system_systemdataset" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	sys_pool VARCHAR(1024) NOT NULL,
	sys_uuid VARCHAR(32) NOT NULL,
	sys_uuid_b VARCHAR(32)
);
INSERT INTO "system_systemdataset" VALUES(1,'','ae32c386e13840b2bf9c0083275e7941',NULL);
CREATE TABLE system_truecommand (
	id integer NOT NULL PRIMARY KEY AUTOINCREMENT,
	api_key TEXT,
	api_key_state VARCHAR(128),
	wg_public_key VARCHAR(255),
	wg_private_key TEXT,
	wg_address VARCHAR(255),
	tc_public_key VARCHAR(255),
	endpoint VARCHAR(255),
	remote_address VARCHAR(255),
	enabled BOOLEAN NOT NULL
);
CREATE TABLE "system_tunable" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	tun_value VARCHAR(512) NOT NULL,
	tun_type VARCHAR(20) NOT NULL,
	tun_comment VARCHAR(100) NOT NULL,
	tun_enabled BOOLEAN NOT NULL,
	tun_var VARCHAR(128) NOT NULL, tun_orig_value VARCHAR(512) DEFAULT '' NOT NULL,
	CONSTRAINT uq_system_tunable_tun_var UNIQUE (tun_var)
);
CREATE TABLE "system_twofactorauthentication" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	window INTEGER NOT NULL,
	services TEXT NOT NULL,
	enabled BOOLEAN NOT NULL
);
CREATE TABLE "system_update" ("id" INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, "upd_autocheck" bool NOT NULL, "upd_train" varchar(50) NOT NULL);
INSERT INTO "system_update" VALUES(1,1,'');
CREATE TABLE "tasks_cloud_backup" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	description VARCHAR(150) NOT NULL,
	path VARCHAR(255) NOT NULL,
	attributes TEXT NOT NULL,
	minute VARCHAR(100) NOT NULL,
	hour VARCHAR(100) NOT NULL,
	daymonth VARCHAR(100) NOT NULL,
	month VARCHAR(100) NOT NULL,
	dayweek VARCHAR(100) NOT NULL,
	pre_script TEXT NOT NULL,
	post_script TEXT NOT NULL,
	snapshot BOOLEAN NOT NULL,
	include TEXT NOT NULL,
	exclude TEXT NOT NULL,
	args TEXT NOT NULL,
	enabled BOOLEAN NOT NULL,
	job TEXT NOT NULL,
	password TEXT NOT NULL,
	credential_id INTEGER NOT NULL,
	keep_last INTEGER NOT NULL,
	transfer_setting VARCHAR(16) DEFAULT 'DEFAULT' NOT NULL,
	absolute_paths BOOLEAN NOT NULL,
	CONSTRAINT fk_tasks_cloud_backup_credential_id_system_cloudcredentials FOREIGN KEY(credential_id) REFERENCES system_cloudcredentials (id)
);
CREATE TABLE "tasks_cloudsync" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	description VARCHAR(150) NOT NULL,
	direction VARCHAR(10) NOT NULL,
	path VARCHAR(255) NOT NULL,
	attributes TEXT NOT NULL,
	minute VARCHAR(100) NOT NULL,
	hour VARCHAR(100) NOT NULL,
	daymonth VARCHAR(100) NOT NULL,
	month VARCHAR(100) NOT NULL,
	dayweek VARCHAR(100) NOT NULL,
	enabled BOOLEAN NOT NULL,
	credential_id INTEGER NOT NULL,
	transfer_mode VARCHAR(20) NOT NULL,
	encryption BOOLEAN NOT NULL,
	filename_encryption BOOLEAN NOT NULL,
	encryption_password VARCHAR(256) NOT NULL,
	encryption_salt VARCHAR(256) NOT NULL,
	args TEXT NOT NULL,
	post_script TEXT NOT NULL,
	pre_script TEXT NOT NULL,
	snapshot BOOLEAN NOT NULL,
	bwlimit TEXT NOT NULL,
	exclude TEXT NOT NULL,
	transfers INTEGER,
	follow_symlinks BOOLEAN NOT NULL,
	include TEXT NOT NULL,
	create_empty_src_dirs BOOLEAN NOT NULL, job TEXT DEFAULT 'null' NOT NULL,
	FOREIGN KEY(credential_id) REFERENCES system_cloudcredentials (id)
);
CREATE TABLE "tasks_cronjob" ("id" INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT, "cron_minute" varchar(100) NOT NULL, "cron_hour" varchar(100) NOT NULL, "cron_daymonth" varchar(100) NOT NULL, "cron_month" varchar(100) NOT NULL, "cron_dayweek" varchar(100) NOT NULL, "cron_user" varchar(60) NOT NULL, "cron_command" TEXT NOT NULL, "cron_description" varchar(200) NOT NULL, "cron_enabled" bool NOT NULL, "cron_stdout" bool NOT NULL, "cron_stderr" bool NOT NULL);
CREATE TABLE "tasks_initshutdown" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	ini_type VARCHAR(15) NOT NULL,
	ini_command VARCHAR(300) NOT NULL,
	ini_script VARCHAR(255),
	ini_when VARCHAR(15) NOT NULL,
	ini_enabled BOOLEAN NOT NULL,
	ini_timeout INTEGER NOT NULL,
	ini_comment VARCHAR(255) NOT NULL
);
CREATE TABLE "tasks_rsync" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	rsync_path VARCHAR(255) NOT NULL,
	rsync_remotehost VARCHAR(120),
	rsync_remotemodule VARCHAR(120),
	rsync_desc VARCHAR(120) NOT NULL,
	rsync_minute VARCHAR(100) NOT NULL,
	rsync_hour VARCHAR(100) NOT NULL,
	rsync_daymonth VARCHAR(100) NOT NULL,
	rsync_month VARCHAR(100) NOT NULL,
	rsync_dayweek VARCHAR(100) NOT NULL,
	rsync_user VARCHAR(60) NOT NULL,
	rsync_recursive BOOLEAN NOT NULL,
	rsync_times BOOLEAN NOT NULL,
	rsync_compress BOOLEAN NOT NULL,
	rsync_archive BOOLEAN NOT NULL,
	rsync_delete BOOLEAN NOT NULL,
	rsync_quiet BOOLEAN NOT NULL,
	rsync_preserveperm BOOLEAN NOT NULL,
	rsync_preserveattr BOOLEAN NOT NULL,
	rsync_extra TEXT NOT NULL,
	rsync_enabled BOOLEAN NOT NULL,
	rsync_mode VARCHAR(20) NOT NULL,
	rsync_remotepath VARCHAR(255) NOT NULL,
	rsync_direction VARCHAR(10) NOT NULL,
	rsync_remoteport SMALLINT,
	rsync_delayupdates BOOLEAN NOT NULL,
	rsync_ssh_credentials_id INTEGER, rsync_job TEXT DEFAULT 'null' NOT NULL,
	CONSTRAINT fk_tasks_rsync_rsync_ssh_credentials_id_system_keychaincredential FOREIGN KEY(rsync_ssh_credentials_id) REFERENCES system_keychaincredential (id)
);
CREATE TABLE "tasks_smarttest" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "smarttest_type" varchar(2) NOT NULL, "smarttest_desc" varchar(120) NOT NULL, "smarttest_hour" varchar(100) NOT NULL, "smarttest_daymonth" varchar(100) NOT NULL, "smarttest_month" varchar(100) NOT NULL, "smarttest_dayweek" varchar(100) NOT NULL, "smarttest_all_disks" bool NOT NULL);
CREATE TABLE "tasks_smarttest_smarttest_disks" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	smarttest_id INTEGER NOT NULL,
	disk_id VARCHAR(100) NOT NULL,
	CONSTRAINT fk_tasks_smarttest_smarttest_disks_disk_id_storage_disk FOREIGN KEY(disk_id) REFERENCES storage_disk (disk_identifier) ON DELETE CASCADE,
	CONSTRAINT fk_tasks_smarttest_smarttest_disks_smarttest_id_tasks_smarttest FOREIGN KEY(smarttest_id) REFERENCES tasks_smarttest (id) ON DELETE CASCADE
);
CREATE TABLE truenas_connect (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	enabled BOOLEAN NOT NULL,
	jwt_token TEXT,
	ips TEXT DEFAULT '[]' NOT NULL,
	registration_details TEXT DEFAULT '{}' NOT NULL,
	status VARCHAR(255) NOT NULL,
	certificate_id INTEGER, account_service_base_url VARCHAR(255) DEFAULT 'https://account-service.dev.ixsystems.net/' NOT NULL, leca_service_base_url VARCHAR(255) DEFAULT 'https://leca-server.dev.ixsystems.net/' NOT NULL, tnc_base_url VARCHAR(255) DEFAULT 'https://truenas.connect.dev.ixsystems.net/' NOT NULL, heartbeat_url VARCHAR(255) DEFAULT 'https://heartbeat-service.staging.truenasconnect.net/' NOT NULL, last_heartbeat_failure_datetime VARCHAR(255),
	CONSTRAINT fk_truenas_connect_certificate_id_system_certificate FOREIGN KEY(certificate_id) REFERENCES system_certificate (id)
);
CREATE TABLE virt_global (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	pool VARCHAR(120),
	bridge VARCHAR(120),
	v4_network VARCHAR(120),
	v6_network VARCHAR(120)
, storage_pools TEXT);
CREATE TABLE "vm_device" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	attributes TEXT NOT NULL,
	vm_id INTEGER NOT NULL,
	"order" INTEGER,
	FOREIGN KEY(vm_id) REFERENCES vm_vm (id)
);
CREATE TABLE "vm_vm" (
	id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
	name VARCHAR(150) NOT NULL,
	description VARCHAR(250) NOT NULL,
	vcpus INTEGER NOT NULL,
	memory INTEGER NOT NULL,
	autostart BOOLEAN NOT NULL,
	time VARCHAR(5) NOT NULL,
	bootloader VARCHAR(50) NOT NULL,
	cores INTEGER NOT NULL,
	threads INTEGER NOT NULL,
	shutdown_timeout INTEGER NOT NULL,
	cpu_mode TEXT DEFAULT 'CUSTOM' NOT NULL,
	cpu_model TEXT,
	hide_from_msr BOOLEAN DEFAULT '0' NOT NULL,
	ensure_display_device BOOLEAN DEFAULT '1' NOT NULL,
	arch_type VARCHAR(255),
	machine_type VARCHAR(255)
, uuid VARCHAR(255) DEFAULT '' NOT NULL, cpuset TEXT, nodeset TEXT, pin_vcpus BOOLEAN DEFAULT '0' NOT NULL, min_memory INTEGER, hyperv_enlightenments BOOLEAN DEFAULT '0' NOT NULL, suspend_on_snapshot BOOLEAN DEFAULT '0' NOT NULL, command_line_args TEXT DEFAULT '' NOT NULL, bootloader_ovmf VARCHAR(1024) DEFAULT 'OVMF_CODE.fd' NOT NULL, trusted_platform_module BOOLEAN DEFAULT '0' NOT NULL, enable_cpu_topology_extension BOOLEAN DEFAULT '0' NOT NULL, enable_secure_boot BOOLEAN DEFAULT '0' NOT NULL);
CREATE UNIQUE INDEX "directoryservice_kerberosrealm_krb_realm" ON "directoryservice_kerberosrealm"("krb_realm");
CREATE UNIQUE INDEX "services_iscsitargettoextent_iscsi_target_id_757cc851_uniq" ON "services_iscsitargettoextent" ("iscsi_target_id", "iscsi_extent_id");
CREATE UNIQUE INDEX services_iscsitargetgroups_iscsi_target_id__iscsi_target_portalgroup_id ON services_iscsitargetgroups (iscsi_target_id, iscsi_target_portalgroup_id);
CREATE UNIQUE INDEX tasks_smarttest_smarttest_disks_smarttest_id__disk_id ON tasks_smarttest_smarttest_disks (smarttest_id, disk_id);
CREATE INDEX ix_services_fibrechanneltotarget_fc_target_id ON services_fibrechanneltotarget (fc_target_id);
CREATE INDEX ix_services_iscsitargetgroups_iscsi_target_id ON services_iscsitargetgroups (iscsi_target_id);
CREATE INDEX ix_services_iscsitargetgroups_iscsi_target_initiatorgroup_id ON services_iscsitargetgroups (iscsi_target_initiatorgroup_id);
CREATE INDEX ix_services_iscsitargetgroups_iscsi_target_portalgroup_id ON services_iscsitargetgroups (iscsi_target_portalgroup_id);
CREATE INDEX ix_services_iscsitargettoextent_iscsi_extent_id ON services_iscsitargettoextent (iscsi_extent_id);
CREATE INDEX ix_services_iscsitargettoextent_iscsi_target_id ON services_iscsitargettoextent (iscsi_target_id);
CREATE INDEX ix_directoryservice_ldap_ldap_certificate_id ON directoryservice_ldap (ldap_certificate_id);
CREATE INDEX ix_directoryservice_ldap_ldap_kerberos_realm_id ON directoryservice_ldap (ldap_kerberos_realm_id);
CREATE INDEX ix_storage_replication_repl_periodic_snapshot_tasks_replication_id ON storage_replication_repl_periodic_snapshot_tasks (replication_id);
CREATE INDEX ix_storage_replication_repl_periodic_snapshot_tasks_task_id ON storage_replication_repl_periodic_snapshot_tasks (task_id);
CREATE INDEX ix_storage_replication_repl_ssh_credentials_id ON storage_replication (repl_ssh_credentials_id);
CREATE INDEX ix_directoryservice_idmap_domain_idmap_domain_certificate_id ON directoryservice_idmap_domain (idmap_domain_certificate_id);
CREATE INDEX ix_network_lagginterfacemembers_lagg_interfacegroup_id ON network_lagginterfacemembers (lagg_interfacegroup_id);
CREATE INDEX ix_system_certificate_cert_acme_id ON system_certificate (cert_acme_id);
CREATE INDEX ix_system_certificate_cert_signedby_id ON system_certificate (cert_signedby_id);
CREATE INDEX ix_system_certificateauthority_cert_signedby_id ON system_certificateauthority (cert_signedby_id);
CREATE INDEX ix_network_alias_alias_interface_id ON network_alias (alias_interface_id);
CREATE INDEX ix_system_kmip_certificate_authority_id ON system_kmip (certificate_authority_id);
CREATE INDEX ix_system_kmip_certificate_id ON system_kmip (certificate_id);
CREATE INDEX ix_tasks_rsync_rsync_ssh_credentials_id ON tasks_rsync (rsync_ssh_credentials_id);
CREATE INDEX ix_tasks_cloudsync_credential_id ON tasks_cloudsync (credential_id);
CREATE INDEX ix_services_iscsitargetportalip_iscsi_target_portalip_portal_id ON services_iscsitargetportalip (iscsi_target_portalip_portal_id);
CREATE UNIQUE INDEX services_iscsitargetportalip_iscsi_target_portalip_ip ON services_iscsitargetportalip (iscsi_target_portalip_ip);
CREATE INDEX ix_account_bsdusers_bsdusr_group_id ON account_bsdusers (bsdusr_group_id);
CREATE INDEX ix_account_twofactor_user_auth_user_id ON account_twofactor_user_auth (user_id);
CREATE UNIQUE INDEX ix_account_twofactor_user_auth_user_sid ON account_twofactor_user_auth (user_sid);
CREATE INDEX ix_directoryservice_activedirectory_ad_kerberos_realm_id ON directoryservice_activedirectory (ad_kerberos_realm_id);
CREATE INDEX ix_system_settings_stg_guicertificate_id ON system_settings (stg_guicertificate_id);
CREATE INDEX ix_system_advanced_adv_syslog_tls_certificate_id ON system_advanced (adv_syslog_tls_certificate_id);
CREATE INDEX ix_system_advanced_adv_syslog_tls_certificate_authority_id ON system_advanced (adv_syslog_tls_certificate_authority_id);
CREATE INDEX ix_services_ftp_ftp_ssltls_certificate_id ON services_ftp (ftp_ssltls_certificate_id);
CREATE INDEX ix_tasks_cloud_backup_credential_id ON tasks_cloud_backup (credential_id);
CREATE INDEX ix_vm_device_vm_id ON vm_device (vm_id);
CREATE INDEX ix_truenas_connect_certificate_id ON truenas_connect (certificate_id);
CREATE INDEX ix_system_acmeregistrationbody_acme_id ON system_acmeregistrationbody (acme_id);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('network_vlan',0);
INSERT INTO "sqlite_sequence" VALUES('system_alertclasses',1);
INSERT INTO "sqlite_sequence" VALUES('system_alertservice',2);
INSERT INTO "sqlite_sequence" VALUES('services_smart',1);
INSERT INTO "sqlite_sequence" VALUES('storage_resilver',1);
INSERT INTO "sqlite_sequence" VALUES('system_email',1);
INSERT INTO "sqlite_sequence" VALUES('tasks_smarttest',0);
INSERT INTO "sqlite_sequence" VALUES('services_iscsitargettoextent',0);
INSERT INTO "sqlite_sequence" VALUES('account_bsdgroupmembership',2);
INSERT INTO "sqlite_sequence" VALUES('network_bridge',0);
INSERT INTO "sqlite_sequence" VALUES('services_fibrechanneltotarget',0);
INSERT INTO "sqlite_sequence" VALUES('services_iscsitargetgroups',0);
INSERT INTO "sqlite_sequence" VALUES('tasks_smarttest_smarttest_disks',0);
INSERT INTO "sqlite_sequence" VALUES('system_failover',0);
INSERT INTO "sqlite_sequence" VALUES('storage_scrub',0);
INSERT INTO "sqlite_sequence" VALUES('services_services',26);
INSERT INTO "sqlite_sequence" VALUES('system_alert',0);
INSERT INTO "sqlite_sequence" VALUES('directoryservice_ldap',1);
INSERT INTO "sqlite_sequence" VALUES('storage_replication_repl_periodic_snapshot_tasks',0);
INSERT INTO "sqlite_sequence" VALUES('storage_encrypteddataset',0);
INSERT INTO "sqlite_sequence" VALUES('system_truecommand',0);
INSERT INTO "sqlite_sequence" VALUES('storage_replication_config',0);
INSERT INTO "sqlite_sequence" VALUES('storage_replication',0);
INSERT INTO "sqlite_sequence" VALUES('directoryservice_idmap_domain',5);
INSERT INTO "sqlite_sequence" VALUES('directoryservice_kerberoskeytab',0);
INSERT INTO "sqlite_sequence" VALUES('network_lagginterfacemembers',0);
INSERT INTO "sqlite_sequence" VALUES('services_iscsitargetextent',0);
INSERT INTO "sqlite_sequence" VALUES('system_acmeregistration',0);
INSERT INTO "sqlite_sequence" VALUES('system_certificate',0);
INSERT INTO "sqlite_sequence" VALUES('system_certificateauthority',0);
INSERT INTO "sqlite_sequence" VALUES('system_keyvalue',2);
INSERT INTO "sqlite_sequence" VALUES('system_migration',0);
INSERT INTO "sqlite_sequence" VALUES('system_tunable',0);
INSERT INTO "sqlite_sequence" VALUES('enclosure_label',0);
INSERT INTO "sqlite_sequence" VALUES('services_snmp',1);
INSERT INTO "sqlite_sequence" VALUES('services_ups',1);
INSERT INTO "sqlite_sequence" VALUES('vm_vm',0);
INSERT INTO "sqlite_sequence" VALUES('filesystem_acltemplate',9);
INSERT INTO "sqlite_sequence" VALUES('network_alias',0);
INSERT INTO "sqlite_sequence" VALUES('system_kmip',0);
INSERT INTO "sqlite_sequence" VALUES('services_iscsitargetauthorizedinitiator',0);
INSERT INTO "sqlite_sequence" VALUES('tasks_rsync',0);
INSERT INTO "sqlite_sequence" VALUES('tasks_cloudsync',0);
INSERT INTO "sqlite_sequence" VALUES('services_iscsitargetportalip',0);
INSERT INTO "sqlite_sequence" VALUES('storage_task',0);
INSERT INTO "sqlite_sequence" VALUES('account_bsdgroups',42);
INSERT INTO "sqlite_sequence" VALUES('account_bsdusers_webui_attribute',0);
INSERT INTO "sqlite_sequence" VALUES('account_bsdusers',32);
INSERT INTO "sqlite_sequence" VALUES('services_ssh',1);
INSERT INTO "sqlite_sequence" VALUES('account_twofactor_user_auth',31);
INSERT INTO "sqlite_sequence" VALUES('storage_volume',0);
INSERT INTO "sqlite_sequence" VALUES('network_globalconfiguration',1);
INSERT INTO "sqlite_sequence" VALUES('sharing_nfs_share',0);
INSERT INTO "sqlite_sequence" VALUES('tasks_initshutdown',0);
INSERT INTO "sqlite_sequence" VALUES('system_systemdataset',1);
INSERT INTO "sqlite_sequence" VALUES('directoryservice_activedirectory',1);
INSERT INTO "sqlite_sequence" VALUES('network_interface_link_address',0);
INSERT INTO "sqlite_sequence" VALUES('system_twofactorauthentication',0);
INSERT INTO "sqlite_sequence" VALUES('network_interfaces',0);
INSERT INTO "sqlite_sequence" VALUES('sharing_cifs_share',0);
INSERT INTO "sqlite_sequence" VALUES('system_settings',1);
INSERT INTO "sqlite_sequence" VALUES('services_iscsitarget',0);
INSERT INTO "sqlite_sequence" VALUES('system_advanced',1);
INSERT INTO "sqlite_sequence" VALUES('services_ftp',1);
INSERT INTO "sqlite_sequence" VALUES('network_lagginterface',0);
INSERT INTO "sqlite_sequence" VALUES('tasks_cloud_backup',0);
INSERT INTO "sqlite_sequence" VALUES('services_iscsitargetportal',0);
INSERT INTO "sqlite_sequence" VALUES('account_api_key',0);
INSERT INTO "sqlite_sequence" VALUES('services_kubernetes',0);
INSERT INTO "sqlite_sequence" VALUES('system_acmednsauthenticator',0);
INSERT INTO "sqlite_sequence" VALUES('vm_device',0);
INSERT INTO "sqlite_sequence" VALUES('reporting_exporters',0);
INSERT INTO "sqlite_sequence" VALUES('services_cifs',1);
INSERT INTO "sqlite_sequence" VALUES('account_privilege',3);
INSERT INTO "sqlite_sequence" VALUES('services_nfs',1);
INSERT INTO "sqlite_sequence" VALUES('system_acmeregistrationbody',0);
COMMIT;
