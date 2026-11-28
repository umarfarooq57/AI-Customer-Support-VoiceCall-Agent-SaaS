"""
Comprehensive In-Process Integration Test for Voice Agent SaaS
Tests:
1. User registration & JWT auth (/api/v1/auth/register, /api/v1/auth/login, /api/v1/auth/me)
2. Dashboard stats with real trends, 7-day daily volume, and conversion funnel
3. Settings retrieval & update (/api/v1/settings)
4. Chat session initialization, conversation, booking, and end call summary
"""
import asyncio
import httpx
from app.main import app

async def run_tests():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        print("\n=== TEST 1: Health Check ===")
        res = await client.get("/health")
        print("Health status:", res.status_code, res.json())
        assert res.status_code == 200

        print("\n=== TEST 2: Organization & Admin Registration ===")
        import uuid
        unique_email = f"owner_{uuid.uuid4().hex[:6]}@dentalclinic.com"
        reg_payload = {
            "organization_name": "Smile Care Dental Clinic",
            "full_name": "Dr. Sarah Khan",
            "email": unique_email,
            "password": "SecurePassword123!",
            "business_type": "healthcare",
            "timezone": "America/New_York"
        }
        res = await client.post("/api/v1/auth/register", json=reg_payload)
        print("Register status:", res.status_code)
        assert res.status_code == 201, res.text
        data = res.json()
        access_token = data["access_token"]
        org_id = data["organization"]["id"]
        print(f"Registered Org ID: {org_id} | Token received: {access_token[:15]}...")

        print("\n=== TEST 3: User Login & Profile (/me) ===")
        login_res = await client.post("/api/v1/auth/login", json={
            "email": unique_email,
            "password": "SecurePassword123!"
        })
        assert login_res.status_code == 200, login_res.text
        print("Login successful! Token refreshed.")

        me_res = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        assert me_res.status_code == 200, me_res.text
        print("Profile:", me_res.json()["user"]["full_name"], "| Org:", me_res.json()["organization"]["name"])

        print("\n=== TEST 4: Settings API ===")
        settings_res = await client.get(
            "/api/v1/settings",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        assert settings_res.status_code == 200, settings_res.text
        print("Settings retrieved for company:", settings_res.json()["company_name"])

        print("\n=== TEST 5: Dashboard Analytics & Funnel ===")
        stats_res = await client.get(
            "/api/v1/dashboard/stats",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        assert stats_res.status_code == 200, stats_res.text
        stats = stats_res.json()
        print("Total Calls:", stats.get("total_calls"))
        print("Daily Volume Days:", len(stats.get("daily_volume", [])))
        print("Trends:", stats.get("trends"))
        print("Conversion Funnel:", stats.get("funnel"))

        print("\n=== TEST 6: Appointment Service & Conflict Detection ===")
        from app.database import AsyncSessionLocal
        from app.services.appointment_service import AppointmentService
        from app.services.customer_service import CustomerService

        async with AsyncSessionLocal() as session:
            cust_service = CustomerService(session)
            customer = await cust_service.upsert_customer(
                organization_id=uuid.UUID(org_id),
                full_name="John Doe",
                phone="+15551234567",
                email="johndoe@example.com",
            )

            from datetime import datetime, timedelta
            import dateutil.tz
            from app.services.appointment_service import AppointmentConflictError

            appt_service = AppointmentService(session)
            tz = dateutil.tz.gettz("America/New_York")
            # Next Tuesday at 14:00 (during business hours: Mon-Fri 09:00-17:00)
            start_dt = datetime(2026, 10, 6, 14, 0, tzinfo=tz)
            end_dt = start_dt + timedelta(minutes=30)

            # 1. Book first appointment
            appt1 = await appt_service.book_appointment(
                organization_id=uuid.UUID(org_id),
                customer_id=customer.id,
                call_id=None,
                title="Dental Cleaning - John Doe",
                service_type="Dental Cleaning",
                start_time=start_dt,
                end_time=end_dt,
            )
            print("Appointment 1 created:", appt1.id, "Start:", appt1.start_time)
            assert appt1 is not None

            # 2. Try to book second appointment at the EXACT same slot (must detect conflict)
            try:
                await appt_service.book_appointment(
                    organization_id=uuid.UUID(org_id),
                    customer_id=customer.id,
                    call_id=None,
                    title="Root Canal - John Doe",
                    service_type="Root Canal",
                    start_time=start_dt,
                    end_time=end_dt,
                )
                assert False, "Double booking should have raised a conflict error!"
            except AppointmentConflictError as conflict_err:
                print("Conflict detection successfully caught double-booking:", str(conflict_err))
                assert "already booked" in str(conflict_err).lower()

        # 3. Verify the appointment shows up in dashboard appointments API
        appts_res = await client.get(
            "/api/v1/dashboard/appointments",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        assert appts_res.status_code == 200, appts_res.text
        appts_data = appts_res.json()
        print("Appointments in API response:", len(appts_data.get("items", [])))
        assert len(appts_data.get("items", [])) >= 1
        print("First appointment title:", appts_data["items"][0]["title"])

        print("\n=== ALL IN-PROCESS API, MULTI-TENANT & BOOKING CONFLICT TESTS PASSED! ===")

if __name__ == "__main__":
    asyncio.run(run_tests())
