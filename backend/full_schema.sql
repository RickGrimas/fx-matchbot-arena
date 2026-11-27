CREATE TABLE admin_users (
	id SERIAL NOT NULL, 
	telegram_id BIGINT NOT NULL, 
	username VARCHAR(64), 
	full_name VARCHAR(128), 
	password_hash VARCHAR(256) NOT NULL, 
	role VARCHAR(32) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	otp_code VARCHAR(16), 
	otp_expires_at TIMESTAMP WITHOUT TIME ZONE, 
	last_login_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE prize_catalog (
	id SERIAL NOT NULL, 
	title VARCHAR(128) NOT NULL, 
	reward_type VARCHAR(32) NOT NULL, 
	amount FLOAT NOT NULL, 
	icon_name VARCHAR(64), 
	color_hex VARCHAR(32), 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE spin_rewards_decoy (
	id SERIAL NOT NULL, 
	slot_index INTEGER NOT NULL, 
	title VARCHAR(128) NOT NULL, 
	reward_type VARCHAR(32) NOT NULL, 
	amount FLOAT NOT NULL, 
	fake_percentage FLOAT NOT NULL, 
	icon_name VARCHAR(64), 
	color_hex VARCHAR(32), 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE spin_rewards_secret (
	id SERIAL NOT NULL, 
	slot_index INTEGER NOT NULL, 
	title VARCHAR(128) NOT NULL, 
	reward_type VARCHAR(32) NOT NULL, 
	amount FLOAT NOT NULL, 
	probability_weight FLOAT NOT NULL, 
	daily_max_drop INTEGER NOT NULL, 
	current_day_drops INTEGER NOT NULL, 
	last_drop_reset_at TIMESTAMP WITHOUT TIME ZONE, 
	is_active BOOLEAN NOT NULL, 
	icon_name VARCHAR(64), 
	color_hex VARCHAR(32), 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE system_settings (
	id SERIAL NOT NULL, 
	key VARCHAR(64) NOT NULL, 
	value_json TEXT NOT NULL, 
	description VARCHAR(256), 
	updated_by VARCHAR(64), 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE tasks (
	id SERIAL NOT NULL, 
	title VARCHAR(150) NOT NULL, 
	description VARCHAR(500), 
	task_type VARCHAR(32) NOT NULL, 
	verification_method VARCHAR(32) NOT NULL, 
	action_type VARCHAR(32) NOT NULL, 
	sponsor_name VARCHAR(128), 
	target_url VARCHAR(500) NOT NULL, 
	target_identifier VARCHAR(150), 
	target_limit INTEGER NOT NULL, 
	current_completions INTEGER NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	is_auto_switch BOOLEAN NOT NULL, 
	queue_order INTEGER NOT NULL, 
	reward_coins INTEGER NOT NULL, 
	reward_spin_tickets INTEGER NOT NULL, 
	required_watch_seconds INTEGER NOT NULL, 
	timer_seconds INTEGER NOT NULL, 
	icon VARCHAR(64) NOT NULL, 
	badge_text VARCHAR(64), 
	is_active BOOLEAN NOT NULL, 
	sort_order INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	telegram_id BIGINT NOT NULL, 
	username VARCHAR(64), 
	language VARCHAR(10) NOT NULL, 
	pubg_id VARCHAR(32), 
	in_game_name VARCHAR(64), 
	first_name VARCHAR(128), 
	bio VARCHAR(300), 
	avatar_url VARCHAR, 
	server VARCHAR(32) NOT NULL, 
	device VARCHAR(32) NOT NULL, 
	play_style VARCHAR(32) NOT NULL, 
	elo_rating FLOAT NOT NULL, 
	matches_played INTEGER NOT NULL, 
	wins INTEGER NOT NULL, 
	losses INTEGER NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	is_banned BOOLEAN NOT NULL, 
	weekly_penalties_count INTEGER NOT NULL, 
	weekly_penalties_reset_at TIMESTAMP WITHOUT TIME ZONE, 
	fps_last_changed_at TIMESTAMP WITHOUT TIME ZONE, 
	coins INTEGER NOT NULL, 
	bonus_spins INTEGER NOT NULL, 
	energy INTEGER NOT NULL, 
	last_energy_updated_at TIMESTAMP WITHOUT TIME ZONE, 
	daily_taps_count INTEGER NOT NULL, 
	daily_taps_reset_at TIMESTAMP WITHOUT TIME ZONE, 
	daily_refills_used INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE admin_audit_logs (
	id SERIAL NOT NULL, 
	admin_id INTEGER, 
	admin_name VARCHAR(128), 
	action VARCHAR(64) NOT NULL, 
	target VARCHAR(128), 
	details TEXT, 
	ip_address VARCHAR(64), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(admin_id) REFERENCES admin_users (id) ON DELETE SET NULL
);

CREATE TABLE admin_permissions (
	id SERIAL NOT NULL, 
	admin_id INTEGER NOT NULL, 
	permission_key VARCHAR(64) NOT NULL, 
	is_enabled BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(admin_id) REFERENCES admin_users (id) ON DELETE CASCADE
);

CREATE TABLE matches (
	id SERIAL NOT NULL, 
	host_id INTEGER NOT NULL, 
	guest_id INTEGER, 
	status VARCHAR(32) NOT NULL, 
	host_score INTEGER, 
	guest_score INTEGER, 
	winner_id INTEGER, 
	room_code VARCHAR(32), 
	verifier_code VARCHAR(8), 
	screenshot_url VARCHAR(512), 
	host_screenshot_url VARCHAR(512), 
	guest_screenshot_url VARCHAR(512), 
	ai_verified BOOLEAN NOT NULL, 
	ai_confidence VARCHAR(32), 
	dispute_reason VARCHAR(512), 
	is_afk_reported BOOLEAN NOT NULL, 
	afk_reported_by_id INTEGER, 
	expires_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(host_id) REFERENCES users (id), 
	FOREIGN KEY(guest_id) REFERENCES users (id), 
	FOREIGN KEY(winner_id) REFERENCES users (id), 
	FOREIGN KEY(afk_reported_by_id) REFERENCES users (id)
);

CREATE TABLE user_tasks (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	task_id INTEGER NOT NULL, 
	status VARCHAR(32) NOT NULL, 
	started_at TIMESTAMP WITHOUT TIME ZONE, 
	completed_at TIMESTAMP WITHOUT TIME ZONE, 
	order_index INTEGER, 
	screenshot_url VARCHAR, 
	local_screenshot_path VARCHAR(500), 
	screenshot_hash VARCHAR(64), 
	ai_response_log TEXT, 
	attempts_count INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_user_task_pair UNIQUE (user_id, task_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(task_id) REFERENCES tasks (id) ON DELETE CASCADE
);

CREATE TABLE ai_logs (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	match_id INTEGER, 
	agent_type VARCHAR(64) NOT NULL, 
	prompt_summary TEXT, 
	response_summary TEXT, 
	status VARCHAR(32) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(match_id) REFERENCES matches (id)
);

CREATE TABLE rating_history (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	elo_before FLOAT NOT NULL, 
	elo_after FLOAT NOT NULL, 
	elo_change FLOAT NOT NULL, 
	match_id INTEGER, 
	reason VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(match_id) REFERENCES matches (id) ON DELETE SET NULL
);