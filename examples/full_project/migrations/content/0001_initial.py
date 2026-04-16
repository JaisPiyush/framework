from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise import fields

class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateModel(
            name='Article',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('title', fields.CharField(max_length=200)),
                ('body', fields.TextField(unique=False)),
                ('indexed', fields.BooleanField(default=False)),
            ],
            options={'table': 'article', 'app': 'content', 'pk_attr': 'id', 'table_description': 'Simple article model for CLI demos.'},
            bases=['Model'],
        ),
    ]
