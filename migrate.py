import asyncio
from database import engine
from sqlalchemy import text

async def migrate():
    print("Starting migration...")
    async with engine.connect() as conn:
        # Проверяем, есть ли уже колонка about
        result = await conn.execute(
            text("PRAGMA table_info(users)")
        )
        columns = await result.fetchall()
        column_names = [col[1] for col in columns]
        
        if 'about' not in column_names:
            # Добавляем колонку about
            await conn.execute(
                text("ALTER TABLE users ADD COLUMN about VARCHAR;")
            )
            await conn.commit()
            print("✅ Column 'about' added successfully!")
        else:
            print("✅ Column 'about' already exists.")
    
    print("Migration completed!")

if __name__ == "__main__":
    asyncio.run(migrate())