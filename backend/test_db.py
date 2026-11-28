
import asyncio

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models import Organization, Customer


async def test_database():
    async with AsyncSessionLocal() as db:
        # Create test organization
        organization = Organization(
            name="Demo Support Company"
        )
        db.add(organization)
        await db.flush()

        # Create test customer
        customer = Customer(
            organization_id=organization.id,
            phone="+923001234567",
            email="sarah@example.com",
            full_name="Sarah Ahmed",
            external_id="CUST-001",
            metadata_json={
                "account_status": "active"
            },
        )
        db.add(customer)

        await db.commit()

        print("Organization created:", organization.id)
        print("Customer created:", customer.id)

        # Read customer back from PostgreSQL
        result = await db.execute(
            select(Customer).where(
                Customer.id == customer.id
            )
        )

        saved_customer = result.scalar_one()

        print("Customer found:", saved_customer.full_name)
        print("Phone:", saved_customer.phone)
        print("Email:", saved_customer.email)


if __name__ == "__main__":
    asyncio.run(test_database())
