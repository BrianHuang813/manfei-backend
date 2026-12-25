import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func
from sqlalchemy.orm import selectinload
from datetime import date
from typing import List, Optional

from database import get_db
from models import User, UserRole, MemberTier, News, Service, Product, Testimonial, Portfolio, WorkLog, Transaction
from schemas import (
    NewsCreate, NewsUpdate, NewsResponse,
    ServiceCreate, ServiceUpdate, ServiceResponse,
    ProductCreate, ProductUpdate, ProductResponse,
    TestimonialCreate, TestimonialUpdate, TestimonialResponse,
    PortfolioCreate, PortfolioUpdate, PortfolioResponse,
    WorkLogResponse,
    BatchSortOrderUpdate,
    MessageResponse,
    UserAdminResponse,
    UserRoleUpdate,
    UserStatusUpdate,
    TransactionCreate, TransactionResponse, TransactionUpdate, TransactionBatchSort,
    InstallmentPayRequest,
    MemberTierUpdate,
    CustomerSummaryResponse,
    CustomerDetailResponse,
)
from auth import require_admin, get_current_user
from utils.clock import local_today

router = APIRouter(dependencies=[Depends(require_admin)])


# ==================== News CRUD ====================

@router.get("/news", response_model=List[NewsResponse])
async def list_news(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """List all news items ordered by sort_order."""
    result = await db.execute(
        select(News)
        .where(News.deleted_at.is_(None))
        .order_by(News.sort_order, News.date.desc())
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/news/{news_id}", response_model=NewsResponse)
async def get_news(news_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific news item."""
    result = await db.execute(select(News).where(News.id == news_id, News.deleted_at.is_(None)))
    news = result.scalar_one_or_none()
    if not news:
        raise HTTPException(status_code=404, detail="News not found")
    return news


@router.post("/news", response_model=NewsResponse, status_code=status.HTTP_201_CREATED)
async def create_news(news: NewsCreate, db: AsyncSession = Depends(get_db)):
    """Create a new news item."""
    # Auto-assign sort_order if not provided or <= 0
    if news.sort_order <= 0:
        max_result = await db.execute(select(func.max(News.sort_order)))
        max_order = max_result.scalar() or 0
        news_dict = news.dict()
        news_dict['sort_order'] = max_order + 1
        db_news = News(**news_dict)
    else:
        db_news = News(**news.dict())
    db.add(db_news)
    await db.commit()
    await db.refresh(db_news)
    return db_news


@router.put("/news/{news_id}", response_model=NewsResponse)
async def update_news(news_id: int, news: NewsUpdate, db: AsyncSession = Depends(get_db)):
    """Update a news item."""
    result = await db.execute(select(News).where(News.id == news_id, News.deleted_at.is_(None)))
    db_news = result.scalar_one_or_none()
    if not db_news:
        raise HTTPException(status_code=404, detail="News not found")
    
    for key, value in news.dict(exclude_unset=True).items():
        setattr(db_news, key, value)
    
    await db.commit()
    await db.refresh(db_news)
    return db_news


@router.delete("/news/{news_id}", response_model=MessageResponse)
async def delete_news(news_id: int, db: AsyncSession = Depends(get_db)):
    """Soft delete a news item."""
    result = await db.execute(select(News).where(News.id == news_id, News.deleted_at.is_(None)))
    db_news = result.scalar_one_or_none()
    if not db_news:
        raise HTTPException(status_code=404, detail="News not found")

    db_news.deleted_at = func.now()
    await db.commit()
    return {"message": "News deleted successfully"}


# ==================== Service CRUD ====================

@router.get("/services", response_model=List[ServiceResponse])
async def list_services(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """List all services ordered by category and sort_order."""
    result = await db.execute(
        select(Service)
        .where(Service.deleted_at.is_(None))
        .order_by(Service.category, Service.sort_order)
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/services/{service_id}", response_model=ServiceResponse)
async def get_service(service_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific service."""
    result = await db.execute(select(Service).where(Service.id == service_id, Service.deleted_at.is_(None)))
    service = result.scalar_one_or_none()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    return service


@router.post("/services", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
async def create_service(service: ServiceCreate, db: AsyncSession = Depends(get_db)):
    """Create a new service."""
    if service.sort_order <= 0:
        max_result = await db.execute(select(func.max(Service.sort_order)))
        max_order = max_result.scalar() or 0
        svc_dict = service.dict()
        svc_dict['sort_order'] = max_order + 1
        db_service = Service(**svc_dict)
    else:
        db_service = Service(**service.dict())
    db.add(db_service)
    await db.commit()
    await db.refresh(db_service)
    return db_service


@router.put("/services/{service_id}", response_model=ServiceResponse)
async def update_service(service_id: int, service: ServiceUpdate, db: AsyncSession = Depends(get_db)):
    """Update a service."""
    result = await db.execute(select(Service).where(Service.id == service_id, Service.deleted_at.is_(None)))
    db_service = result.scalar_one_or_none()
    if not db_service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    for key, value in service.dict(exclude_unset=True).items():
        setattr(db_service, key, value)
    
    await db.commit()
    await db.refresh(db_service)
    return db_service


@router.delete("/services/{service_id}", response_model=MessageResponse)
async def delete_service(service_id: int, db: AsyncSession = Depends(get_db)):
    """Soft delete a service."""
    result = await db.execute(select(Service).where(Service.id == service_id, Service.deleted_at.is_(None)))
    db_service = result.scalar_one_or_none()
    if not db_service:
        raise HTTPException(status_code=404, detail="Service not found")

    db_service.deleted_at = func.now()
    await db.commit()
    return {"message": "Service deleted successfully"}


# ==================== Product CRUD ====================

@router.get("/products", response_model=List[ProductResponse])
async def list_products(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """List all products ordered by sort_order."""
    result = await db.execute(
        select(Product)
        .where(Product.deleted_at.is_(None))
        .order_by(Product.sort_order)
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/products/{product_id}", response_model=ProductResponse)
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific product."""
    result = await db.execute(select(Product).where(Product.id == product_id, Product.deleted_at.is_(None)))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(product: ProductCreate, db: AsyncSession = Depends(get_db)):
    """Create a new product."""
    if product.sort_order <= 0:
        max_result = await db.execute(select(func.max(Product.sort_order)))
        max_order = max_result.scalar() or 0
        prod_dict = product.dict()
        prod_dict['sort_order'] = max_order + 1
        db_product = Product(**prod_dict)
    else:
        db_product = Product(**product.dict())
    db.add(db_product)
    await db.commit()
    await db.refresh(db_product)
    return db_product


@router.put("/products/{product_id}", response_model=ProductResponse)
async def update_product(product_id: int, product: ProductUpdate, db: AsyncSession = Depends(get_db)):
    """Update a product."""
    result = await db.execute(select(Product).where(Product.id == product_id, Product.deleted_at.is_(None)))
    db_product = result.scalar_one_or_none()
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    for key, value in product.dict(exclude_unset=True).items():
        setattr(db_product, key, value)
    
    await db.commit()
    await db.refresh(db_product)
    return db_product


@router.delete("/products/{product_id}", response_model=MessageResponse)
async def delete_product(product_id: int, db: AsyncSession = Depends(get_db)):
    """Soft delete a product."""
    result = await db.execute(select(Product).where(Product.id == product_id, Product.deleted_at.is_(None)))
    db_product = result.scalar_one_or_none()
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")

    db_product.deleted_at = func.now()
    await db.commit()
    return {"message": "Product deleted successfully"}


# ==================== Testimonial CRUD ====================

@router.get("/testimonials", response_model=List[TestimonialResponse])
async def list_testimonials(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """List all testimonials ordered by sort_order."""
    result = await db.execute(
        select(Testimonial)
        .where(Testimonial.deleted_at.is_(None))
        .order_by(Testimonial.sort_order)
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/testimonials/{testimonial_id}", response_model=TestimonialResponse)
async def get_testimonial(testimonial_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific testimonial."""
    result = await db.execute(select(Testimonial).where(Testimonial.id == testimonial_id, Testimonial.deleted_at.is_(None)))
    testimonial = result.scalar_one_or_none()
    if not testimonial:
        raise HTTPException(status_code=404, detail="Testimonial not found")
    return testimonial


@router.post("/testimonials", response_model=TestimonialResponse, status_code=status.HTTP_201_CREATED)
async def create_testimonial(testimonial: TestimonialCreate, db: AsyncSession = Depends(get_db)):
    """Create a new testimonial."""
    if testimonial.sort_order <= 0:
        max_result = await db.execute(select(func.max(Testimonial.sort_order)))
        max_order = max_result.scalar() or 0
        test_dict = testimonial.dict()
        test_dict['sort_order'] = max_order + 1
        db_testimonial = Testimonial(**test_dict)
    else:
        db_testimonial = Testimonial(**testimonial.dict())
    db.add(db_testimonial)
    await db.commit()
    await db.refresh(db_testimonial)
    return db_testimonial


@router.put("/testimonials/{testimonial_id}", response_model=TestimonialResponse)
async def update_testimonial(testimonial_id: int, testimonial: TestimonialUpdate, db: AsyncSession = Depends(get_db)):
    """Update a testimonial."""
    result = await db.execute(select(Testimonial).where(Testimonial.id == testimonial_id, Testimonial.deleted_at.is_(None)))
    db_testimonial = result.scalar_one_or_none()
    if not db_testimonial:
        raise HTTPException(status_code=404, detail="Testimonial not found")
    
    for key, value in testimonial.dict(exclude_unset=True).items():
        setattr(db_testimonial, key, value)
    
    await db.commit()
    await db.refresh(db_testimonial)
    return db_testimonial


@router.delete("/testimonials/{testimonial_id}", response_model=MessageResponse)
async def delete_testimonial(testimonial_id: int, db: AsyncSession = Depends(get_db)):
    """Soft delete a testimonial."""
    result = await db.execute(select(Testimonial).where(Testimonial.id == testimonial_id, Testimonial.deleted_at.is_(None)))
    db_testimonial = result.scalar_one_or_none()
    if not db_testimonial:
        raise HTTPException(status_code=404, detail="Testimonial not found")

    db_testimonial.deleted_at = func.now()
    await db.commit()
    return {"message": "Testimonial deleted successfully"}


# ==================== Portfolio CRUD ====================

@router.get("/portfolio", response_model=List[PortfolioResponse])
async def list_portfolio(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """List all portfolio items ordered by sort_order."""
    result = await db.execute(
        select(Portfolio)
        .options(selectinload(Portfolio.service))
        .where(Portfolio.deleted_at.is_(None))
        .order_by(Portfolio.sort_order)
        .offset(skip)
        .limit(limit)
    )
    items = result.scalars().all()
    # Enrich with service_name
    enriched = []
    for item in items:
        data = {
            "id": item.id,
            "title": item.title,
            "description": item.description,
            "image_url": item.image_url,
            "category": item.category,
            "service_id": item.service_id,
            "is_active": item.is_active,
            "display_order": item.display_order,
            "sort_order": item.sort_order,
            "created_at": item.created_at,
            "updated_at": item.updated_at,
            "service_name": item.service.name if item.service else None,
        }
        enriched.append(data)
    return enriched


@router.get("/portfolio/{portfolio_id}", response_model=PortfolioResponse)
async def get_portfolio(portfolio_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific portfolio item."""
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.deleted_at.is_(None)))
    portfolio = result.scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return portfolio


@router.post("/portfolio", response_model=PortfolioResponse, status_code=status.HTTP_201_CREATED)
async def create_portfolio(portfolio: PortfolioCreate, db: AsyncSession = Depends(get_db)):
    """Create a new portfolio item."""
    port_dict = portfolio.dict()
    # Sync display_order to sort_order for unified ordering
    if port_dict.get('display_order', 0) > 0 and port_dict.get('sort_order', 0) <= 0:
        port_dict['sort_order'] = port_dict['display_order']
    # Auto-assign sort_order if not provided
    if port_dict.get('sort_order', 0) <= 0:
        max_result = await db.execute(select(func.max(Portfolio.sort_order)))
        max_order = max_result.scalar() or 0
        port_dict['sort_order'] = max_order + 1
    # Keep display_order in sync with sort_order
    port_dict['display_order'] = port_dict['sort_order']
    db_portfolio = Portfolio(**port_dict)
    db.add(db_portfolio)
    await db.commit()
    await db.refresh(db_portfolio)
    # Return with service_name
    svc_name = None
    if db_portfolio.service_id:
        svc_result = await db.execute(select(Service).where(Service.id == db_portfolio.service_id))
        svc = svc_result.scalar_one_or_none()
        if svc:
            svc_name = svc.name
    return {
        **{c.name: getattr(db_portfolio, c.name) for c in db_portfolio.__table__.columns},
        "service_name": svc_name,
    }


@router.put("/portfolio/{portfolio_id}", response_model=PortfolioResponse)
async def update_portfolio(portfolio_id: int, portfolio: PortfolioUpdate, db: AsyncSession = Depends(get_db)):
    """Update a portfolio item."""
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.deleted_at.is_(None)))
    db_portfolio = result.scalar_one_or_none()
    if not db_portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    
    for key, value in portfolio.dict(exclude_unset=True).items():
        setattr(db_portfolio, key, value)
    # Keep display_order in sync with sort_order
    if db_portfolio.sort_order != db_portfolio.display_order:
        db_portfolio.display_order = db_portfolio.sort_order
    
    await db.commit()
    await db.refresh(db_portfolio)
    return db_portfolio


@router.delete("/portfolio/{portfolio_id}", response_model=MessageResponse)
async def delete_portfolio(portfolio_id: int, db: AsyncSession = Depends(get_db)):
    """Soft delete a portfolio item."""
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.deleted_at.is_(None)))
    db_portfolio = result.scalar_one_or_none()
    if not db_portfolio:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    db_portfolio.deleted_at = func.now()
    await db.commit()
    return {"message": "Portfolio deleted successfully"}


# ==================== Batch Sort Order Update ====================

@router.patch("/news/reorder", response_model=MessageResponse)
async def reorder_news(update: BatchSortOrderUpdate, db: AsyncSession = Depends(get_db)):
    """Batch update sort order for news items."""
    for item in update.items:
        result = await db.execute(select(News).where(News.id == item.id))
        news = result.scalar_one_or_none()
        if news:
            news.sort_order = item.sort_order
    
    await db.commit()
    return {"message": "News reordered successfully"}


@router.patch("/services/reorder", response_model=MessageResponse)
async def reorder_services(update: BatchSortOrderUpdate, db: AsyncSession = Depends(get_db)):
    """Batch update sort order for services."""
    for item in update.items:
        result = await db.execute(select(Service).where(Service.id == item.id))
        service = result.scalar_one_or_none()
        if service:
            service.sort_order = item.sort_order
    
    await db.commit()
    return {"message": "Services reordered successfully"}


@router.patch("/products/reorder", response_model=MessageResponse)
async def reorder_products(update: BatchSortOrderUpdate, db: AsyncSession = Depends(get_db)):
    """Batch update sort order for products."""
    for item in update.items:
        result = await db.execute(select(Product).where(Product.id == item.id))
        product = result.scalar_one_or_none()
        if product:
            product.sort_order = item.sort_order
    
    await db.commit()
    return {"message": "Products reordered successfully"}


@router.patch("/testimonials/reorder", response_model=MessageResponse)
async def reorder_testimonials(update: BatchSortOrderUpdate, db: AsyncSession = Depends(get_db)):
    """Batch update sort order for testimonials."""
    for item in update.items:
        result = await db.execute(select(Testimonial).where(Testimonial.id == item.id))
        testimonial = result.scalar_one_or_none()
        if testimonial:
            testimonial.sort_order = item.sort_order
    
    await db.commit()
    return {"message": "Testimonials reordered successfully"}


@router.patch("/portfolio/reorder", response_model=MessageResponse)
async def reorder_portfolio(update: BatchSortOrderUpdate, db: AsyncSession = Depends(get_db)):
    """Batch update sort order for portfolio items."""
    for item in update.items:
        result = await db.execute(select(Portfolio).where(Portfolio.id == item.id))
        portfolio = result.scalar_one_or_none()
        if portfolio:
            portfolio.sort_order = item.sort_order
    
    await db.commit()
    return {"message": "Portfolio reordered successfully"}


# ==================== Staff Work Logs (Admin View) ====================

@router.get("/staff/logs", response_model=List[WorkLogResponse])
async def list_all_work_logs(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
    user_id: uuid.UUID = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
):
    """List all staff work logs with optional filters."""
    query = select(WorkLog).where(WorkLog.deleted_at.is_(None)).order_by(
        WorkLog.date.desc(), WorkLog.created_at.desc(), WorkLog.id.desc()
    )
    
    if user_id:
        query = query.where(WorkLog.user_id == user_id)
    if start_date:
        query = query.where(WorkLog.date >= start_date)
    if end_date:
        query = query.where(WorkLog.date <= end_date)
    
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    work_logs = result.scalars().all()
    
    # Enrich with user and service names
    enriched_logs = []
    for log in work_logs:
        log_dict = {
            "id": log.id,
            "user_id": log.user_id,
            "date": log.date,
            "service_id": log.service_id,
            "custom_task_name": log.custom_task_name,
            "hours": log.hours,
            "created_at": log.created_at,
            "updated_at": log.updated_at,
            "user_display_name": None,
            "service_name": None
        }
        
        # Get user display name
        user_result = await db.execute(select(User).where(User.id == log.user_id))
        user = user_result.scalar_one_or_none()
        if user:
            log_dict["user_display_name"] = user.display_name
        
        # Get service name if applicable
        if log.service_id:
            service_result = await db.execute(select(Service).where(Service.id == log.service_id))
            service = service_result.scalar_one_or_none()
            if service:
                log_dict["service_name"] = service.name
        
        enriched_logs.append(log_dict)
    
    return enriched_logs


# ==================== User Management ====================

@router.get("/users", response_model=List[UserAdminResponse])
async def list_users(
    db: AsyncSession = Depends(get_db),
):
    """List all users for admin management, ordered by created_at descending."""
    result = await db.execute(
        select(User).where(User.deleted_at.is_(None)).order_by(User.created_at.desc())
    )
    return result.scalars().all()


@router.patch("/users/{user_id}/role", response_model=UserAdminResponse)
async def update_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a user's role. Prevents demoting the last administrator."""
    # Find target user
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail="使用者不存在")

    # Suicide protection: prevent last admin from demoting themselves
    if (
        target_user.id == current_user.id
        and payload.role != UserRole.admin
    ):
        admin_count_result = await db.execute(
            select(func.count()).select_from(User).where(
                User.role == UserRole.admin,
                User.is_active == True,
            )
        )
        admin_count = admin_count_result.scalar()
        if admin_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="無法降級最後一位管理員",
            )

    # Also protect demoting ANY admin if they are the last one
    if (
        target_user.role == UserRole.admin
        and payload.role != UserRole.admin
    ):
        admin_count_result = await db.execute(
            select(func.count()).select_from(User).where(
                User.role == UserRole.admin,
                User.is_active == True,
            )
        )
        admin_count = admin_count_result.scalar()
        if admin_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="無法降級最後一位管理員",
            )

    target_user.role = payload.role
    await db.commit()
    await db.refresh(target_user)
    return target_user


@router.patch("/users/{user_id}/status", response_model=UserAdminResponse)
async def update_user_status(
    user_id: uuid.UUID,
    payload: UserStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a user's active status. Prevents self-ban and banning the last admin."""
    # Find target user
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail="使用者不存在")

    # Suicide protection: cannot ban yourself
    if target_user.id == current_user.id and not payload.is_active:
        raise HTTPException(
            status_code=400,
            detail="無法停用自己的帳號",
        )

    # Protect last admin from being deactivated
    if (
        target_user.role == UserRole.admin
        and not payload.is_active
    ):
        admin_count_result = await db.execute(
            select(func.count()).select_from(User).where(
                User.role == UserRole.admin,
                User.is_active == True,
            )
        )
        admin_count = admin_count_result.scalar()
        if admin_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="無法停用最後一位管理員",
            )

    target_user.is_active = payload.is_active
    await db.commit()
    await db.refresh(target_user)
    return target_user


# ==================== Customer Management ====================

@router.get("/customers", response_model=List[CustomerSummaryResponse])
async def list_customers(
    db: AsyncSession = Depends(get_db),
):
    """List all customers with aggregated transaction stats."""
    result = await db.execute(
        select(User)
        .where(User.role == UserRole.customer, User.deleted_at.is_(None))
        .order_by(User.created_at.desc())
    )
    customers = result.scalars().all()

    enriched = []
    for c in customers:
        # Get transaction stats
        stats_result = await db.execute(
            select(
                func.count(Transaction.id).label("txn_count"),
                func.coalesce(func.sum(Transaction.amount), 0).label("total_spent"),
            )
            .where(
                Transaction.user_id == c.id,
                Transaction.deleted_at.is_(None),
            )
        )
        row = stats_result.one()
        enriched.append({
            "id": c.id,
            "line_user_id": c.line_user_id,
            "display_name": c.display_name,
            "role": c.role,
            "tier": c.tier,
            "is_active": c.is_active,
            "created_at": c.created_at,
            "transaction_count": row.txn_count,
            "total_spent": row.total_spent,
        })
    return enriched


@router.get("/customers/{user_id}", response_model=CustomerDetailResponse)
async def get_customer_detail(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a single customer's full detail including transactions."""
    result = await db.execute(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="顧客不存在")

    # Fetch transactions ordered by sort_order (custom order), then by created_at for secondary sort
    txn_result = await db.execute(
        select(Transaction)
        .where(Transaction.user_id == user_id, Transaction.deleted_at.is_(None))
        .order_by(Transaction.sort_order.asc(), Transaction.created_at.desc())
    )
    transactions = txn_result.scalars().all()

    total_spent = sum(t.amount for t in transactions)

    return {
        "id": customer.id,
        "line_user_id": customer.line_user_id,
        "display_name": customer.display_name,
        "role": customer.role,
        "tier": customer.tier,
        "is_active": customer.is_active,
        "created_at": customer.created_at,
        "updated_at": customer.updated_at,
        "transaction_count": len(transactions),
        "total_spent": total_spent,
        "transactions": transactions,
    }


@router.patch("/customers/{user_id}/tier", response_model=UserAdminResponse)
async def update_customer_tier(
    user_id: uuid.UUID,
    payload: MemberTierUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a customer's member tier."""
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail="顧客不存在")

    target_user.tier = payload.tier
    await db.commit()
    await db.refresh(target_user)
    return target_user


@router.post("/customers/{user_id}/transactions", response_model=TransactionResponse, status_code=201)
async def create_customer_transaction(
    user_id: uuid.UUID,
    payload: TransactionCreate,
    db: AsyncSession = Depends(get_db),
):
    """Manually add a transaction / consumption record for a customer."""
    # Verify customer exists
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail="顧客不存在")

    # Determine transaction_date: use provided value or default to today
    transaction_date = payload.transaction_date or local_today()

    # Get next sort_order for this user (max existing + 1)
    max_sort_result = await db.execute(
        select(func.max(Transaction.sort_order))
        .where(Transaction.user_id == user_id, Transaction.deleted_at.is_(None))
    )
    max_sort = max_sort_result.scalar() or -1
    next_sort_order = max_sort + 1

    txn = Transaction(
        user_id=user_id,
        service_name=payload.service_name,
        amount=payload.amount,
        transaction_date=transaction_date,
        sort_order=next_sort_order,
        is_installment=payload.is_installment,
        total_installments=payload.total_installments if payload.is_installment else None,
        amount_per_installment=payload.amount_per_installment if payload.is_installment else None,
        paid_installments=0,
        paid_amount=0,
    )
    db.add(txn)
    await db.commit()
    await db.refresh(txn)
    return txn


@router.delete("/customers/{user_id}/transactions/{txn_id}", response_model=MessageResponse)
async def delete_customer_transaction(
    user_id: uuid.UUID,
    txn_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Soft-delete a transaction record."""
    result = await db.execute(
        select(Transaction).where(
            Transaction.id == txn_id,
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        )
    )
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="消費記錄不存在")

    txn.deleted_at = func.now()
    await db.commit()
    return {"message": "消費記錄已刪除"}


@router.put("/customers/{user_id}/transactions/{txn_id}", response_model=TransactionResponse)
async def update_customer_transaction(
    user_id: uuid.UUID,
    txn_id: uuid.UUID,
    payload: TransactionUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update transaction details (service_name, amount, transaction_date, total_installments, amount_per_installment)."""
    result = await db.execute(
        select(Transaction).where(
            Transaction.id == txn_id,
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        )
    )
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="消費記錄不存在")

    # Handle is_installment toggle first (before other field updates)
    if payload.is_installment is not None and payload.is_installment != txn.is_installment:
        if txn.paid_installments > 0:
            raise HTTPException(status_code=400, detail="已有繳款紀錄，無法變更分期狀態")
        if payload.is_installment:
            total = payload.total_installments
            per = payload.amount_per_installment
            if not total or not per:
                raise HTTPException(status_code=400, detail="開啟分期付款需提供總期數和每期金額")
            txn.total_installments = total
            txn.amount_per_installment = per
        else:
            txn.total_installments = None
            txn.amount_per_installment = None
        txn.is_installment = payload.is_installment

    # Update only provided fields
    if payload.service_name is not None:
        txn.service_name = payload.service_name
    if payload.amount is not None:
        txn.amount = payload.amount
    if payload.transaction_date is not None:
        txn.transaction_date = payload.transaction_date
    if txn.is_installment:
        if payload.total_installments is not None:
            if payload.total_installments < (txn.paid_installments or 0):
                raise HTTPException(status_code=400, detail="總期數不可小於已繳期數")
            txn.total_installments = payload.total_installments
        if payload.amount_per_installment is not None:
            txn.amount_per_installment = payload.amount_per_installment

    # updated_at will be auto-updated by SQLAlchemy onupdate
    await db.commit()
    await db.refresh(txn)
    return txn


@router.post("/customers/{user_id}/transactions/{txn_id}/pay", response_model=TransactionResponse)
async def pay_installment(
    user_id: uuid.UUID,
    txn_id: uuid.UUID,
    payload: InstallmentPayRequest,
    db: AsyncSession = Depends(get_db),
):
    """Record one installment payment, incrementing paid_installments and paid_amount."""
    result = await db.execute(
        select(Transaction).where(
            Transaction.id == txn_id,
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        )
    )
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="消費記錄不存在")
    if not txn.is_installment:
        raise HTTPException(status_code=400, detail="此記錄非分期付款")
    if txn.paid_installments >= txn.total_installments:
        raise HTTPException(status_code=400, detail="分期已全數繳清")

    remaining = txn.amount - txn.paid_amount
    if payload.amount > remaining:
        raise HTTPException(status_code=400, detail="繳款金額超過剩餘金額")

    txn.paid_installments += 1
    txn.paid_amount += payload.amount
    await db.commit()
    await db.refresh(txn)
    return txn


@router.patch("/customers/{user_id}/transactions/reorder", response_model=MessageResponse)
async def reorder_customer_transactions(
    user_id: uuid.UUID,
    payload: TransactionBatchSort,
    db: AsyncSession = Depends(get_db),
):
    """Batch update transaction sort order."""
    # Verify all transactions belong to this user
    txn_ids = [item.id for item in payload.items]
    verify_result = await db.execute(
        select(func.count(Transaction.id)).where(
            Transaction.id.in_(txn_ids),
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        )
    )
    count = verify_result.scalar()
    if count != len(payload.items):
        raise HTTPException(status_code=400, detail="部分消費記錄不存在或不屬於該顧客")

    # Update sort orders
    for item in payload.items:
        result = await db.execute(
            select(Transaction).where(Transaction.id == item.id)
        )
        txn = result.scalar_one_or_none()
        if txn:
            txn.sort_order = item.sort_order

    await db.commit()
    return {"message": "消費記錄順序已更新"}


@router.patch("/customers/{user_id}/profile", response_model=UserAdminResponse)
async def update_customer_profile(
    user_id: uuid.UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
):
    """Admin endpoint to update customer's display_name."""
    result = await db.execute(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="顧客不存在")

    # Only allow updating display_name
    if "display_name" in payload:
        user.display_name = payload["display_name"]

    await db.commit()
    await db.refresh(user)
    return user


# ==================== Dashboard Stats ====================

@router.get("/dashboard/stats")
async def get_dashboard_stats(db: AsyncSession = Depends(get_db)):
    """Get dashboard statistics for admin overview."""
    from datetime import datetime, timedelta
    from models import SiteSetting

    # Count totals and active counts for each resource
    async def count_resource(model, active_field="is_active"):
        total_result = await db.execute(select(func.count()).select_from(model).where(model.deleted_at.is_(None)))
        total = total_result.scalar()
        if hasattr(model, active_field):
            active_result = await db.execute(
                select(func.count()).select_from(model).where(
                    getattr(model, active_field) == True,
                    model.deleted_at.is_(None),
                )
            )
            active = active_result.scalar()
        else:
            active = total
        return {"total": total, "active": active}

    news_stats = await count_resource(News)
    services_stats = await count_resource(Service)
    products_stats = await count_resource(Product, "is_stock")
    testimonials_stats = await count_resource(Testimonial)
    portfolio_stats = await count_resource(Portfolio)

    # User stats
    user_total_result = await db.execute(select(func.count()).select_from(User).where(User.deleted_at.is_(None)))
    user_total = user_total_result.scalar()
    
    role_counts = {}
    for role in UserRole:
        role_result = await db.execute(
            select(func.count()).select_from(User).where(User.role == role, User.deleted_at.is_(None))
        )
        role_counts[role.value] = role_result.scalar()

    # Recent activity: get latest 10 updated items across all content types
    recent_items = []
    
    # News
    news_result = await db.execute(
        select(News).where(News.deleted_at.is_(None)).order_by(News.updated_at.desc()).limit(3)
    )
    for item in news_result.scalars().all():
        recent_items.append({
            "type": "news",
            "type_label": "最新消息",
            "title": item.title,
            "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        })

    # Services
    svc_result = await db.execute(
        select(Service).where(Service.deleted_at.is_(None)).order_by(Service.updated_at.desc()).limit(3)
    )
    for item in svc_result.scalars().all():
        recent_items.append({
            "type": "service",
            "type_label": "服務項目",
            "title": item.name,
            "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        })

    # Products
    prod_result = await db.execute(
        select(Product).where(Product.deleted_at.is_(None)).order_by(Product.updated_at.desc()).limit(3)
    )
    for item in prod_result.scalars().all():
        recent_items.append({
            "type": "product",
            "type_label": "產品",
            "title": item.name,
            "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        })

    # Testimonials
    test_result = await db.execute(
        select(Testimonial).where(Testimonial.deleted_at.is_(None)).order_by(Testimonial.updated_at.desc()).limit(2)
    )
    for item in test_result.scalars().all():
        recent_items.append({
            "type": "testimonial",
            "type_label": "客戶評價",
            "title": item.customer_name,
            "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        })

    # Portfolio
    port_result = await db.execute(
        select(Portfolio).where(Portfolio.deleted_at.is_(None)).order_by(Portfolio.updated_at.desc()).limit(2)
    )
    for item in port_result.scalars().all():
        recent_items.append({
            "type": "portfolio",
            "type_label": "對比圖",
            "title": item.title,
            "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        })

    # Sort all by updated_at desc and take top 10
    recent_items.sort(key=lambda x: x["updated_at"] or "", reverse=True)
    recent_items = recent_items[:10]

    return {
        "counts": {
            "news": news_stats,
            "services": services_stats,
            "products": products_stats,
            "testimonials": testimonials_stats,
            "portfolio": portfolio_stats,
            "users": {
                "total": user_total,
                "roles": role_counts,
            },
        },
        "recent_activity": recent_items,
    }


# ==================== Site Settings ====================

@router.get("/settings")
async def get_site_settings(db: AsyncSession = Depends(get_db)):
    """Get all site settings as a key-value object."""
    from models import SiteSetting
    result = await db.execute(select(SiteSetting))
    settings_list = result.scalars().all()
    return {s.key: s.value for s in settings_list}


@router.put("/settings")
async def update_site_settings(
    payload: dict,
    db: AsyncSession = Depends(get_db),
):
    """Batch update site settings. Accepts a dict of {key: value}."""
    from models import SiteSetting
    for key, value in payload.items():
        result = await db.execute(select(SiteSetting).where(SiteSetting.key == key))
        setting = result.scalar_one_or_none()
        if setting:
            setting.value = str(value) if value is not None else ""
        else:
            db.add(SiteSetting(key=key, value=str(value) if value is not None else ""))
    await db.commit()
    # Return updated settings
    result = await db.execute(select(SiteSetting))
    settings_list = result.scalars().all()
    return {s.key: s.value for s in settings_list}
