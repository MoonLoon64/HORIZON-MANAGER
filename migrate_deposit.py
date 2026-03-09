import asyncio
from database import engine
from sqlalchemy import text

async def migrate_deposit():
    print("Starting deposit migration...")
    async with engine.connect() as conn:
        # Проверяем, есть ли уже таблица deposits
        result = await conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='deposits'")
        )
        exists = result.fetchone()
        
        if not exists:
            # Создаём таблицу deposits
            await conn.execute(text("""
                CREATE TABLE deposits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id BIGINT NOT NULL,
                    amount FLOAT NOT NULL,
                    status VARCHAR NOT NULL DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    withdrawal_requested_at TIMESTAMP,
                    withdrawal_completed_at TIMESTAMP,
                    withdrawal_destination VARCHAR,
                    crypto_invoice_id VARCHAR,
                    admin_id BIGINT,
                    FOREIGN KEY (user_id) REFERENCES users (tg_id)
                )
            """))
            await conn.commit()
            print("✅ Table 'deposits' created successfully!")
        else:
            print("✅ Table 'deposits' already exists.")
    
    print("Deposit migration completed!")

if __name__ == "__main__":
    asyncio.run(migrate_deposit())