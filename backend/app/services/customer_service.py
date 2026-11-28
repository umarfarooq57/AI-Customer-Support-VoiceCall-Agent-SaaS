import structlog
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Customer


logger = structlog.get_logger()


class CustomerService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_customer_by_phone(
        self,
        phone: str,
        organization_id: UUID,
    ) -> Customer | None:
        logger.info(
            "attempt_customer_lookup_by_phone",
            phone=phone,
            organization_id=str(organization_id),
        )

        stmt = select(Customer).where(
            Customer.phone == phone,
            Customer.organization_id == organization_id,
        )

        result = await self.session.execute(stmt)
        customer = result.scalar_one_or_none()

        if customer is not None:
            logger.info(
                "customer_found_by_phone",
                customer_id=str(customer.id),
                organization_id=str(organization_id),
            )
            return customer

        logger.info(
            "customer_not_found_by_phone",
            phone=phone,
            organization_id=str(organization_id),
        )

        return None

    async def get_customer_by_id(
        self,
        customer_id: UUID,
        organization_id: UUID,
    ) -> Customer | None:
        logger.info(
            "attempt_customer_lookup_by_id",
            customer_id=str(customer_id),
            organization_id=str(organization_id),
        )

        stmt = select(Customer).where(
            Customer.id == customer_id,
            Customer.organization_id == organization_id,
        )

        result = await self.session.execute(stmt)
        customer = result.scalar_one_or_none()

        if customer is not None:
            logger.info(
                "customer_found_by_id",
                customer_id=str(customer.id),
                organization_id=str(organization_id),
            )
            return customer

        logger.info(
            "customer_not_found_by_id",
            customer_id=str(customer_id),
            organization_id=str(organization_id),
        )

        return None

    async def upsert_customer(
        self,
        organization_id: UUID,
        full_name: str,
        phone: str | None = None,
        email: str | None = None,
    ) -> Customer:
        """
        Creates or updates a customer based on phone number (or email if phone is None).
        Used primarily during or after a call when lead data is collected.
        """
        customer = None
        if phone:
            customer = await self.get_customer_by_phone(phone, organization_id)
            
        if customer:
            logger.info("upsert_updating_customer", customer_id=str(customer.id))
            if full_name and full_name.lower() != "unknown":
                customer.full_name = full_name
            if email:
                customer.email = email
        else:
            logger.info("upsert_creating_new_customer", phone=phone, email=email)
            customer = Customer(
                organization_id=organization_id,
                full_name=full_name or "Unknown Caller",
                phone=phone,
                email=email
            )
            self.session.add(customer)
            
        await self.session.commit()
        await self.session.refresh(customer)
        return customer