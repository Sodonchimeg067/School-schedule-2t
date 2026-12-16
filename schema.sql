-- PostgreSQL DDL (src/models.py-оос автоматаар үүсгэв). SQLite дээр SQLAlchemy create_all() ашиглана.
CREATE TABLE rooms (
	id SERIAL NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	capacity INTEGER NOT NULL, 
	special_requirement VARCHAR(100), 
	PRIMARY KEY (id), 
	CONSTRAINT ck_rooms_capacity CHECK (capacity > 0), 
	UNIQUE (name)
);

CREATE INDEX ix_rooms_id ON rooms (id);

CREATE TABLE subjects (
	id SERIAL NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	max_students INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_subjects_max CHECK (max_students > 0), 
	UNIQUE (name)
);

CREATE INDEX ix_subjects_id ON subjects (id);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	username VARCHAR(50) NOT NULL, 
	full_name VARCHAR(100), 
	hashed_password VARCHAR(200) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	class_name VARCHAR(10), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_role CHECK (role IN ('admin','manager','teacher','student'))
);

CREATE UNIQUE INDEX ix_users_username ON users (username);
CREATE INDEX ix_users_id ON users (id);

CREATE TABLE notifications (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	message VARCHAR(300) NOT NULL, 
	is_read BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notifications_id ON notifications (id);

CREATE TABLE schedules (
	id SERIAL NOT NULL, 
	teacher_id INTEGER NOT NULL, 
	subject_id INTEGER NOT NULL, 
	room_id INTEGER NOT NULL, 
	day_of_week VARCHAR(10) NOT NULL, 
	time_slot INTEGER NOT NULL, 
	class_name VARCHAR(10), 
	status VARCHAR(20) DEFAULT 'draft' NOT NULL, 
	created_by INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_schedule_status CHECK (status IN ('draft','published','cancelled')), 
	CONSTRAINT ck_schedule_day CHECK (day_of_week IN ('Даваа','Мягмар','Лхагва','Пүрэв','Баасан')), 
	CONSTRAINT ck_schedule_slot CHECK (time_slot BETWEEN 1 AND 8), 
	FOREIGN KEY(teacher_id) REFERENCES users (id), 
	FOREIGN KEY(subject_id) REFERENCES subjects (id), 
	FOREIGN KEY(room_id) REFERENCES rooms (id), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE UNIQUE INDEX uq_teacher_slot_active ON schedules (teacher_id, day_of_week, time_slot) WHERE status <> 'cancelled';
CREATE UNIQUE INDEX uq_room_slot_active ON schedules (room_id, day_of_week, time_slot) WHERE status <> 'cancelled';
CREATE INDEX ix_schedules_id ON schedules (id);

CREATE TABLE student_selections (
	id SERIAL NOT NULL, 
	student_id INTEGER NOT NULL, 
	subject_id INTEGER NOT NULL, 
	teacher_id INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_selection UNIQUE (student_id, subject_id), 
	FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(subject_id) REFERENCES subjects (id) ON DELETE CASCADE, 
	FOREIGN KEY(teacher_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_student_selections_id ON student_selections (id);

CREATE TABLE teacher_availabilities (
	id SERIAL NOT NULL, 
	teacher_id INTEGER NOT NULL, 
	day_of_week VARCHAR(10) NOT NULL, 
	time_slot INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_availability UNIQUE (teacher_id, day_of_week, time_slot), 
	CONSTRAINT ck_av_day CHECK (day_of_week IN ('Даваа','Мягмар','Лхагва','Пүрэв','Баасан')), 
	CONSTRAINT ck_av_slot CHECK (time_slot BETWEEN 1 AND 8), 
	FOREIGN KEY(teacher_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_teacher_availabilities_id ON teacher_availabilities (id);

