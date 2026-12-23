"""增量迁移：为已有数据库补齐后续成员新增的列与索引；不删除现有数据库和数据。

`Base.metadata.create_all` 只会建缺失的表，不会给已存在的表补列，
所以历史开发库必须靠这里的 ALTER TABLE 追平 ORM 定义。函数必须可重复执行。
"""

import re

from sqlalchemy import inspect, text

# 成员D（F28–F36）新增列：表名 -> {列名: SQL 声明}
_COLUMN_ADDITIONS = {
    'users': {
        # F31 账号启停
        'active': 'BOOLEAN NOT NULL DEFAULT 1',
    },
    'orders': {
        # F28 订单号、商品与规格
        'order_no': 'VARCHAR(32)',
        'item_name': "VARCHAR(100) NOT NULL DEFAULT ''",
        'spec': "JSON NOT NULL DEFAULT '{}'",
        'quantity': 'INTEGER NOT NULL DEFAULT 1',
        'unit_price': 'FLOAT NOT NULL DEFAULT 0',
        'original_amount': 'FLOAT NOT NULL DEFAULT 0',
        'discount_amount': 'FLOAT NOT NULL DEFAULT 0',
        'coupon_code': "VARCHAR(40) NOT NULL DEFAULT ''",
        'contact': "VARCHAR(120) NOT NULL DEFAULT ''",
        'remark': "TEXT NOT NULL DEFAULT ''",
        # F30 交付信息
        'delivery_path': "VARCHAR(500) NOT NULL DEFAULT ''",
        'delivered_at': 'DATETIME',
        'download_count': 'INTEGER NOT NULL DEFAULT 0',
        'last_download_at': 'DATETIME',
        'updated_at': 'DATETIME',
    },
    'works': {
        # F34 生成内容审核标记
        'review_status': "VARCHAR(20) NOT NULL DEFAULT 'none'",
        'review_note': "TEXT NOT NULL DEFAULT ''",
        'reviewed_by': 'INTEGER REFERENCES users(id)',
        'reviewed_at': 'DATETIME',
    },
    'templates': {
        # F32 内容管理补充字段
        'description': "TEXT NOT NULL DEFAULT ''",
        'is_background': 'BOOLEAN NOT NULL DEFAULT 0',
        'sort_order': 'INTEGER NOT NULL DEFAULT 0',
        'updated_at': 'DATETIME',
    },
}

# 迁移后回填：老记录的 NOT NULL 列需要有意义的值
_BACKFILL = (
    ('orders', "UPDATE orders SET order_no = 'LS' || id WHERE order_no IS NULL OR order_no = ''"),
    ('orders', "UPDATE orders SET item_name = 'AI 照相馆成片' WHERE item_name IS NULL "
               "OR item_name = ''"),
    ('orders', 'UPDATE orders SET quantity = 1 WHERE quantity IS NULL OR quantity < 1'),
    ('orders', 'UPDATE orders SET unit_price = amount WHERE unit_price IS NULL OR unit_price <= 0'),
    ('orders', 'UPDATE orders SET original_amount = amount WHERE original_amount IS NULL OR original_amount <= 0'),
    ('orders', 'UPDATE orders SET discount_amount = 0 WHERE discount_amount IS NULL'),
    ('orders', "UPDATE orders SET coupon_code = '' WHERE coupon_code IS NULL"),
    ('orders', "UPDATE orders SET status = 'pending' WHERE status IS NULL OR status = ''"),
    ('users', 'UPDATE users SET active = 1 WHERE active IS NULL'),
    ('works', "UPDATE works SET review_status = 'none' WHERE review_status IS NULL "
              "OR review_status = ''"),
    ('templates', "UPDATE templates SET is_background = 1 WHERE category = 'background'"),
)

# 索引单独建：SQLite 的 ALTER TABLE 不能带 UNIQUE
_INDEXES = (
    ('orders', 'CREATE UNIQUE INDEX IF NOT EXISTS ix_orders_order_no ON orders (order_no)'),
    ('works', 'CREATE INDEX IF NOT EXISTS ix_works_review_status ON works (review_status)'),
    ('templates', 'CREATE INDEX IF NOT EXISTS ix_templates_active ON templates (active)'),
)

_REFERENCE = re.compile(r'REFERENCES\s+([A-Za-z_][A-Za-z0-9_]*)')


def migrate_works(engine):
    """作品/订单/模板的历史迁移（保留原函数名，成员C 的测试与脚本仍在调用）。"""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    columns = ({column['name'] for column in inspector.get_columns('works')}
               if 'works' in tables else set())
    additions = {
        'category': "VARCHAR(30) NOT NULL DEFAULT 'general'",
        'result_index': 'INTEGER NOT NULL DEFAULT 0',
        'edit_params': "JSON NOT NULL DEFAULT '{}'",
        'source_path': "VARCHAR(512) NOT NULL DEFAULT ''",
        'source_work_id': 'INTEGER REFERENCES works(id)',
    }
    with engine.begin() as connection:
        if 'users' in tables:
            user_columns = {column['name'] for column in inspector.get_columns('users')}
            for name, declaration in {
                'phone': "VARCHAR(24) NOT NULL DEFAULT ''",
                'avatar_path': "VARCHAR(500) NOT NULL DEFAULT ''",
                'creation_preferences': "JSON NOT NULL DEFAULT '{}'",
            }.items():
                if name not in user_columns:
                    connection.execute(text(f'ALTER TABLE users ADD COLUMN {name} {declaration}'))
        for name, declaration in additions.items():
            if 'works' in tables and name not in columns:
                connection.execute(text(f'ALTER TABLE works ADD COLUMN {name} {declaration}'))
        # dev 的 ORM 包新增时间字段；旧记录没有原始时间，只能回填迁移时间。
        for table in ('works', 'orders', 'templates'):
            if table not in tables:
                continue
            names = {column['name'] for column in inspector.get_columns(table)}
            if 'created_at' not in names:
                connection.execute(text(f'ALTER TABLE {table} ADD COLUMN created_at DATETIME'))
                connection.execute(text(
                    f'UPDATE {table} SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL'
                ))


def migrate_member_d(engine):
    """成员D F28–F36 的增量迁移：补齐 orders/works/templates/users 的新列并回填。"""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    # 先一次性取快照：DDL 之后再查同一 inspector 会拿到缓存结果
    existing = {table: {column['name'] for column in inspector.get_columns(table)}
                for table in tables}

    with engine.begin() as connection:
        for table, additions in _COLUMN_ADDITIONS.items():
            if table not in tables:
                continue
            for name, declaration in additions.items():
                if name in existing[table]:
                    continue
                # 引用的表还不存在时只建普通整数列，避免迁移脚本在残缺库上失败
                match = _REFERENCE.search(declaration)
                if match and match.group(1) not in tables:
                    declaration = re.sub(r'\s+REFERENCES\s+[A-Za-z_][A-Za-z0-9_]*',
                                         '', declaration)
                connection.execute(
                    text(f'ALTER TABLE {table} ADD COLUMN {name} {declaration}')
                )
        for table, statement in _BACKFILL:
            if table in tables:
                connection.execute(text(statement))
        for table, statement in _INDEXES:
            if table in tables:
                connection.execute(text(statement))


def migrate_schema(engine):
    """应用启动时调用的总入口：历史迁移 + 成员D 迁移，可重复执行。"""
    migrate_works(engine)
    migrate_member_d(engine)
