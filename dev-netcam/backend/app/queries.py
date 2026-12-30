"""Core RBAC SQL, kept as plain strings so it can be tested directly against PostgreSQL."""

# Cameras on which a user holds a permission.
ALLOWED_CAMERAS = """
SELECT uc.camera_id
FROM user_cameras uc
JOIN users u ON u.id = uc.user_id AND u.enabled
JOIN role_permissions rp ON rp.role_id = uc.role_id
WHERE uc.user_id = :user_id AND rp.permission = :permission
"""

# Everything a user may do, per camera.
USER_GRANTS = """
SELECT uc.camera_id, r.name AS role, rp.permission
FROM user_cameras uc
JOIN roles r ON r.id = uc.role_id
JOIN role_permissions rp ON rp.role_id = uc.role_id
WHERE uc.user_id = :user_id
"""

ROLES = """
SELECT r.name, r.description, array_agg(rp.permission ORDER BY rp.permission) AS permissions
FROM roles r JOIN role_permissions rp ON rp.role_id = r.id
GROUP BY r.id ORDER BY r.id
"""

USER_LIST = """
SELECT u.id, u.username, u.enabled, u.created_at,
       COALESCE(json_agg(json_build_object('camera_id', uc.camera_id, 'role', r.name)
                         ORDER BY uc.camera_id) FILTER (WHERE uc.camera_id IS NOT NULL), '[]') AS cameras
FROM users u
LEFT JOIN user_cameras uc ON uc.user_id = u.id
LEFT JOIN roles r ON r.id = uc.role_id
GROUP BY u.id ORDER BY u.username
"""

CLEAR_ASSIGNMENTS = "DELETE FROM user_cameras WHERE user_id = :user_id"

ASSIGN = """
INSERT INTO user_cameras (user_id, camera_id, role_id)
SELECT :user_id, :camera_id, id FROM roles WHERE name = :role
"""
