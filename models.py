from datetime import datetime
from sqlalchemy import Column, Integer, BigInteger, String, Float, Boolean, DateTime, Text, Enum, ForeignKey, Index
from sqlalchemy.orm import relationship
from database import Base
import enum

class DealStatus(str, enum.Enum):
    PENDING = "⏳ Ожидание оплаты"
    PAID = "💰 Оплачено"
    GOODS_SENT = "📦 Товар передан"
    CONFIRMED = "✅ Сделка завершена"
    DISPUTE = "🚩 Спор открыт"
    CANCELLED = "❌ Отменено"
    EXPIRED = "⌛ Просрочено"

class ReputationType(str, enum.Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"

class DepositStatus(str, enum.Enum):
    PENDING_PAYMENT = "pending_payment"
    ACTIVE = "active"
    WITHDRAWAL_PENDING = "pending"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"

class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    tg_id = Column(BigInteger, unique=True, nullable=False)
    username = Column(String, nullable=True)
    full_name = Column(String, nullable=True)
    about = Column(String, nullable=True)
    registered_at = Column(DateTime, default=datetime.utcnow)
    is_blocked = Column(Boolean, default=False)
    last_activity = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    deals_as_buyer = relationship("Deal", foreign_keys="Deal.buyer_id", back_populates="buyer")
    deals_as_seller = relationship("Deal", foreign_keys="Deal.seller_id", back_populates="seller")
    reputation_given = relationship("Reputation", foreign_keys="Reputation.from_user_id", back_populates="from_user")
    reputation_received = relationship("Reputation", foreign_keys="Reputation.to_user_id", back_populates="to_user")
    balance = relationship("UserBalance", back_populates="user", uselist=False)
    deposits = relationship("Deposit", back_populates="user")
    payment_trackers = relationship("PaymentTracker", back_populates="user")

class Deal(Base):
    __tablename__ = "deals"
    
    id = Column(Integer, primary_key=True)
    deal_id = Column(String, unique=True, nullable=False)
    buyer_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    seller_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    amount = Column(Float, nullable=False)
    description = Column(Text, nullable=False)
    status = Column(Enum(DealStatus), default=DealStatus.PENDING)
    crypto_invoice_id = Column(String, nullable=True)
    crypto_pay_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    webhook_processed = Column(Boolean, default=False)
    webhook_attempts = Column(Integer, default=0)
    
    buyer = relationship("User", foreign_keys=[buyer_id], back_populates="deals_as_buyer")
    seller = relationship("User", foreign_keys=[seller_id], back_populates="deals_as_seller")
    
    __table_args__ = (
        Index('ix_deals_status', 'status'),
        Index('ix_deals_created_at', 'created_at'),
        Index('ix_deals_invoice_id', 'crypto_invoice_id'),
    )

class Reputation(Base):
    __tablename__ = "reputation"
    
    id = Column(Integer, primary_key=True)
    from_user_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    to_user_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    type = Column(Enum(ReputationType), nullable=False)
    amount = Column(Float, nullable=True)
    comment = Column(Text, nullable=True)
    screenshot_file_id = Column(String, nullable=True)
    message_link = Column(String, nullable=True)
    chat_id = Column(BigInteger, nullable=False)
    message_id = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    from_user = relationship("User", foreign_keys=[from_user_id], back_populates="reputation_given")
    to_user = relationship("User", foreign_keys=[to_user_id], back_populates="reputation_received")
    
    __table_args__ = (
        Index('ix_reputation_to_user', 'to_user_id'),
        Index('ix_reputation_created', 'created_at'),
    )

class RequiredChannel(Base):
    __tablename__ = "required_channels"
    
    id = Column(Integer, primary_key=True)
    channel_username = Column(String, unique=True, nullable=False)
    channel_id = Column(BigInteger, nullable=True)
    title = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class AdminSetting(Base):
    __tablename__ = "admin_settings"
    
    id = Column(Integer, primary_key=True)
    commission_percent = Column(Float, default=3.0)
    support_username = Column(String, default="Fermer_oz")
    updated_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class UserBalance(Base):
    __tablename__ = "user_balances"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False, unique=True)
    balance = Column(Float, default=0.0)
    total_earned = Column(Float, default=0.0)
    total_withdrawn = Column(Float, default=0.0)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = relationship("User", back_populates="balance")

class WithdrawRequest(Base):
    __tablename__ = "withdraw_requests"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String, default="pending")
    crypto_pay_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    admin_id = Column(BigInteger, nullable=True)
    
    user = relationship("User")

class Deposit(Base):
    __tablename__ = "deposits"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(Enum(DepositStatus), default=DepositStatus.PENDING_PAYMENT)
    created_at = Column(DateTime, default=datetime.utcnow)
    withdrawal_requested_at = Column(DateTime, nullable=True)
    withdrawal_completed_at = Column(DateTime, nullable=True)
    withdrawal_destination = Column(String, nullable=True)
    crypto_invoice_id = Column(String, nullable=True)
    admin_id = Column(BigInteger, nullable=True)
    
    user = relationship("User", back_populates="deposits")
    
    __table_args__ = (
        Index('ix_deposits_user_id', 'user_id'),
        Index('ix_deposits_status', 'status'),
        Index('ix_deposits_invoice_id', 'crypto_invoice_id'),
    )

class PaymentTracker(Base):
    __tablename__ = "payment_trackers"
    
    id = Column(Integer, primary_key=True)
    payment_type = Column(String, nullable=False)
    payment_id = Column(String, nullable=False)
    invoice_id = Column(String, nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.tg_id"), nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(Enum(PaymentStatus), default=PaymentStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    attempts = Column(Integer, default=0)
    last_check = Column(DateTime, nullable=True)
    webhook_received = Column(Boolean, default=False)
    
    user = relationship("User", back_populates="payment_trackers")
    
    __table_args__ = (
        Index('ix_payment_tracker_invoice', 'invoice_id'),
        Index('ix_payment_tracker_status', 'status'),
        Index('ix_payment_tracker_expires', 'expires_at'),
    )