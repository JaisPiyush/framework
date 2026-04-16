from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise import fields

class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateModel(
            name='Task',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('title', fields.CharField(max_length=200)),
                ('done', fields.BooleanField(default=False)),
            ],
            options={'table': 'task', 'app': 'main', 'pk_attr': 'id', 'table_description': 'Simple task model for single-file mode.'},
            bases=['Model'],
        ),
    ]
