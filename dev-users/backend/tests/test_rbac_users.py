from uuid import uuid4

from httpx import AsyncClient


async def test_two_part_greenrich_and_customer_project_rbac(client: AsyncClient) -> None:
    # 1. Login as sole highest-level Thanos user ('psuwan')
    login = await client.post(
        "/api/v1/auth/login",
        json={"username": "psuwan", "password": "@dmin4All"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "psuwan"
    assert me.json()["is_superuser"] is True

    # Creating a second superuser is forbidden (only psuwan is Thanos)
    second_su = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "fake_thanos",
            "email": "fake@greenrich.co.th",
            "password": "Password!123",
            "user_type": "greenrich",
            "is_superuser": True,
        },
    )
    assert second_su.status_code == 403

    # 2. PART 1: The GreenRich (Owner) -> Systems & System RBAC
    systems_resp = await client.get("/api/v1/greenrich/systems", headers=headers)
    assert systems_resp.status_code == 200
    systems = {s["code"]: s["id"] for s in systems_resp.json()}
    assert {"platform", "solar_pump", "netcam", "notify", "upimage"}.issubset(systems)

    roles_resp = await client.get("/api/v1/roles", headers=headers)
    roles = {r["name"]: r["id"] for r in roles_resp.json()}

    suffix = uuid4().hex[:6]
    eng_resp = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": f"gr_eng_{suffix}",
            "email": f"gr_eng_{suffix}@greenrich.co.th",
            "full_name": "Somchai Engineer",
            "password": "Password!123",
            "user_type": "greenrich",
            "job_title": "Solar Pump Lead",
        },
    )
    assert eng_resp.status_code == 201
    eng_id = eng_resp.json()["id"]

    # Assign GreenRich owner user to solar_pump with owner_engineer role
    assign_resp = await client.post(
        "/api/v1/greenrich/assignments",
        headers=headers,
        json={
            "user_id": eng_id,
            "system_id": systems["solar_pump"],
            "role_id": roles["owner_engineer"],
            "granted_permissions": [],
            "denied_permissions": [],
        },
    )
    assert assign_resp.status_code == 201
    assert "solar_pump:control:critical" in assign_resp.json()["effective_permissions"]

    # Access check: allowed on solar_pump, denied on netcam (unassigned)
    chk_solar = await client.post(
        "/api/v1/access/check",
        headers=headers,
        json={
            "user_id": eng_id,
            "system_code": "solar_pump",
            "permission": "solar_pump:control:critical",
        },
    )
    assert chk_solar.status_code == 200
    assert chk_solar.json()["allowed"] is True

    chk_netcam = await client.post(
        "/api/v1/access/check",
        headers=headers,
        json={
            "user_id": eng_id,
            "system_code": "netcam",
            "permission": "netcam:camera:read",
        },
    )
    assert chk_netcam.status_code == 200
    assert chk_netcam.json()["allowed"] is False

    # 3. PART 2: The Customers -> Projects with independent per-project RBAC
    cust_resp = await client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "code": f"CUST-{suffix}",
            "name": f"Siam Agro {suffix}",
            "contact_email": "ops@siamagro.test",
        },
    )
    assert cust_resp.status_code == 201
    cust_id = cust_resp.json()["id"]

    cust_user_resp = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": f"cust_u_{suffix}",
            "email": f"cust_u_{suffix}@siamagro.com",
            "full_name": "Niran Operator",
            "password": "Password!123",
            "user_type": "customer",
            "customer_id": cust_id,
            "job_title": "Site Manager",
        },
    )
    assert cust_user_resp.status_code == 201
    cust_user_id = cust_user_resp.json()["id"]

    proj_a = await client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "customer_id": cust_id,
            "code": f"PA-{suffix}",
            "site_key": f"site_a_{suffix}",
            "name": "North Pump Station",
            "system_codes": ["solar_pump", "netcam"],
        },
    )
    proj_b = await client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "customer_id": cust_id,
            "code": f"PB-{suffix}",
            "site_key": f"site_b_{suffix}",
            "name": "South Pump Station",
            "system_codes": ["solar_pump"],
        },
    )
    assert proj_a.status_code == 201
    assert proj_b.status_code == 201
    proj_a_id = proj_a.json()["id"]
    proj_b_id = proj_b.json()["id"]

    # On Project A: project_operator (can send commands)
    mem_a = await client.post(
        f"/api/v1/projects/{proj_a_id}/members",
        headers=headers,
        json={"user_id": cust_user_id, "role_id": roles["project_operator"]},
    )
    assert mem_a.status_code == 201

    # On Project B: project_viewer (read-only, cannot send commands)
    mem_b = await client.post(
        f"/api/v1/projects/{proj_b_id}/members",
        headers=headers,
        json={"user_id": cust_user_id, "role_id": roles["project_viewer"]},
    )
    assert mem_b.status_code == 201

    chk_pa = await client.post(
        "/api/v1/access/check",
        headers=headers,
        json={
            "user_id": cust_user_id,
            "project_id": proj_a_id,
            "permission": "solar_pump:control:send",
        },
    )
    assert chk_pa.json()["allowed"] is True

    chk_pb = await client.post(
        "/api/v1/access/check",
        headers=headers,
        json={
            "user_id": cust_user_id,
            "project_id": proj_b_id,
            "permission": "solar_pump:control:send",
        },
    )
    assert chk_pb.json()["allowed"] is False

    # Assign GreenRich owner engineer to take care of Customer Siam Agro
    owner_cust_assign = await client.post(
        "/api/v1/greenrich/customer-assignments",
        headers=headers,
        json={
            "user_id": eng_id,
            "customer_id": cust_id,
            "role_id": roles["owner_engineer"],
        },
    )
    assert owner_cust_assign.status_code == 201

    # Owner engineer can now access Customer's Project A via customer assignment
    chk_owner_proj = await client.post(
        "/api/v1/access/check",
        headers=headers,
        json={
            "user_id": eng_id,
            "project_id": proj_a_id,
            "permission": "solar_pump:control:critical",
        },
    )
    assert chk_owner_proj.status_code == 200
    assert chk_owner_proj.json()["allowed"] is True

    # Audit logs recorded
    audits = await client.get("/api/v1/audit-logs", headers=headers)
    assert audits.status_code == 200
    assert len(audits.json()) >= 4

    # 4. Downstream service credential verification (/auth/verify)
    verify_thanos = await client.post(
        "/api/v1/auth/verify",
        json={"username": "psuwan", "password": "@dmin4All", "system_code": "netcam"},
    )
    assert verify_thanos.status_code == 200
    vt = verify_thanos.json()
    assert vt["valid"] is True
    assert vt["is_superuser"] is True
    assert "netcam:camera:write" in vt["permissions"]

    verify_cust = await client.post(
        "/api/v1/auth/verify",
        json={"username": f"cust_u_{suffix}", "password": "Password!123"},
    )
    assert verify_cust.status_code == 200
    vc = verify_cust.json()
    assert vc["valid"] is True
    assert vc["is_superuser"] is False
    assert f"site_a_{suffix}" in vc["site_keys"]
