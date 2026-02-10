import boto3
from adapters.email_adapters.ses_adapter import AmazonEmailAdapter, EmailTemplateEditor
from config import CONFIG


# This where binding for the adapters take place
def get_email_client():
    ses_client = boto3.client(
        'ses',
        region_name=CONFIG.auth.aws_region_name,
        aws_access_key_id=CONFIG.auth.aws_access_key_id,
        aws_secret_access_key=CONFIG.auth.aws_secret_access_key,
    )
    return ses_client


email_client = AmazonEmailAdapter(client=get_email_client())
template_editor = EmailTemplateEditor()
