from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('wiki', '0079_add_mcp_document_section'),
    ]

    operations = [
        migrations.AddField(
            model_name='sitevisitdailystat',
            name='replay_page_views',
            field=models.PositiveBigIntegerField(db_default=0, default=0),
        ),
    ]
