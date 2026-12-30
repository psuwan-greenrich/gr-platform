CREATE TABLE users (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username      varchar(32)  NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9_.-]{3,32}$'),
    password_hash varchar(200) NOT NULL,
    enabled       boolean      NOT NULL DEFAULT true,
    token_version integer      NOT NULL DEFAULT 0,
    created_at    timestamptz  NOT NULL DEFAULT now()
);

CREATE TABLE roles (
    id          smallint     PRIMARY KEY,
    name        varchar(20)  NOT NULL UNIQUE,
    description varchar(200) NOT NULL
);

CREATE TABLE permissions (
    code        varchar(40)  PRIMARY KEY,
    description varchar(200) NOT NULL
);

CREATE TABLE role_permissions (
    role_id    smallint    NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission varchar(40) NOT NULL REFERENCES permissions(code) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission)
);

-- One role per user per camera. No row means no access.
CREATE TABLE user_cameras (
    user_id    integer     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    camera_id  integer     NOT NULL REFERENCES cameras(id) ON DELETE CASCADE,
    role_id    smallint    NOT NULL REFERENCES roles(id),
    granted_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, camera_id)
);

CREATE INDEX ix_user_cameras_camera_id ON user_cameras (camera_id);

INSERT INTO roles (id, name, description) VALUES
    (1, 'viewer', 'Watch live video and play recordings'),
    (2, 'operator', 'Viewer, plus download, event history and editing name and notes');

INSERT INTO permissions (code, description) VALUES
    ('live.view', 'Watch live video'),
    ('recording.view', 'List and play recordings'),
    ('recording.download', 'Download recordings'),
    ('event.view', 'See connect and disconnect history'),
    ('camera.update_info', 'Edit camera name and notes');

INSERT INTO role_permissions (role_id, permission) VALUES
    (1, 'live.view'), (1, 'recording.view'),
    (2, 'live.view'), (2, 'recording.view'), (2, 'recording.download'),
    (2, 'event.view'), (2, 'camera.update_info');
