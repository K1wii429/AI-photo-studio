"""已有作品表的增量迁移；不删除现有数据库和数据。"""

from sqlalchemy import inspect, text


def migrate_works(engine):
    inspector = inspect(engine)
    if 'works' not in inspector.get_table_names():
        return
    columns = {column['name'] for column in inspector.get_columns('works')}
    additions = {
        'category': "VARCHAR(30) NOT NULL DEFAULT 'general'",
        'result_index': 'INTEGER NOT NULL DEFAULT 0',
        'edit_params': "JSON NOT NULL DEFAULT '{}'",
        'source_path': "VARCHAR(512) NOT NULL DEFAULT ''",
        'source_work_id': 'INTEGER REFERENCES works(id)',
    }
    with engine.begin() as connection:
        for name, declaration in additions.items():
            if name not in columns:
                connection.execute(text(f'ALTER TABLE works ADD COLUMN {name} {declaration}'))
