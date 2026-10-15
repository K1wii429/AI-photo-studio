"""已有用户及作品表的增量迁移；不删除现有数据库和数据。"""

from sqlalchemy import inspect, text


def migrate_works(engine):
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
