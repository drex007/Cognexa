import logging
import os
from typing import Optional, List

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from utils import env_constructor


class MongoConfig(BaseModel):
    username: Optional[str]
    password: Optional[str]
    cluster: str
    db_name: str


class AuthConfig(BaseModel):
    google_oauth_client_id: Optional[str]
    google_oauth_client_secret: Optional[str]
    server_oauth_client_id: Optional[List[Optional[str]]]
    server_oauth_client_secret: Optional[str]
    google_oauth_client_id_android: Optional[str]
    google_oauth_client_id_ios: Optional[str]
    apple_key_id: Optional[str]
    apple_private_key: Optional[str]
    apple_issuer_id: Optional[str]
    apple_service_id: Optional[str]
    apple_bundle_id: Optional[str]
    openai_audience: Optional[str]
    aws_access_key_id: Optional[str]
    aws_secret_access_key: Optional[str]
    aws_region_name: Optional[str]
    secret: Optional[str]
    server_audience: Optional[str]
    access_lifetime_seconds: Optional[int]
    refresh_lifetime_seconds: Optional[int]
    base_domain: Optional[str]


class ClientConfig(BaseModel):
    auth_page_url: str
    backend_url: Optional[str] = None
    sender_email_address: str
    frontend_url: Optional[str] = None
    form_inference_url: Optional[str] = None


class BaseUsageConfig(BaseModel):
    max_units: int = 0
    plan_max_units: int = 0

    def set_plan_max_unit(self, amount: int):
        self.plan_max_units = amount


class BaseAPIPlanConfig(BaseUsageConfig):
    name: Optional[str] = None
    plan_name: Optional[str] = None
    supported_roles: Optional[List[str]] = None
    max_number_of_files_uploaded: int = Field(..., description="Maximum number of files a user can upload")
    max_number_of_auto_filled_form: int = Field(..., description="Maximum number of forms a user can fill")
    max_number_of_digital_forms_created: int = Field(..., description="Maximum number of forms a user can create")
    max_file_size: int = Field(..., description="Maximum total file size in MB")
    max_api_keys: Optional[int]
    max_source_documents: int = Field(
        ..., description="Maximum number of source documents a user can use for auto-filling a form"
    )


class BasePlanConfig(BaseUsageConfig):
    name: str = Field(..., description="Plan name")
    supported_roles: Optional[List[str]] = Field(
        ["premium", "pro", "enterprise"], description="Roles supported by this plan"
    )
    max_number_of_files_uploaded: int = Field(..., description="Maximum number of files a user can upload")
    max_number_of_auto_filled_form: int = Field(..., description="Maximum number of forms a user can fill")
    max_number_of_digital_forms_created: int = Field(..., description="Maximum number of forms a user can create")
    max_file_size: int = Field(..., description="Maximum total file size in MB")


class FreePlanConfig(BasePlanConfig):
    pass


class ProPlanConfig(BasePlanConfig):
    pass


class EnterprisePlanConfig(BasePlanConfig):
    pass


class PremiumPlanConfig(BasePlanConfig):
    pass


class PlanConfig(BaseModel):
    free: FreePlanConfig
    pro: ProPlanConfig
    premium: PremiumPlanConfig
    enterprise: EnterprisePlanConfig
    api_free: BaseAPIPlanConfig
    api_premium: BaseAPIPlanConfig
    api_enterprise: BaseAPIPlanConfig


class AIModel(BaseModel):
    name: Optional[str]
    base_url: Optional[str] = None
    deployment_name: Optional[str]
    api_key: Optional[str]
    api_version: Optional[str] = None
    max_tokens: Optional[int]


class ModelConfig(BaseModel):
    gpt3_1106: Optional[AIModel]
    gpt4o_mini: Optional[AIModel]


class Subscription(BaseModel):
    product_id: str
    monthly: Optional[List[str]] = []
    yearly: Optional[List[str]] = []


class ProSubscription(Subscription):
    pass


class PremiumSubscription(Subscription):
    pass


class ProductConfig(BaseModel):
    premium: PremiumSubscription
    pro: ProSubscription


class OneTimePurchase(BaseModel):
    credit: Optional[List[str]]


class StripeConfig(BaseModel):
    frontend_return_url: str
    frontend_success_url: str
    frontend_cancel_url: str
    api_key: Optional[str]
    one_time_purchase: Optional[OneTimePurchase]
    product: ProductConfig


class RevenueCatSubscription(BaseModel):
    weekly: Optional[List[str]]
    monthly: List[str]
    yearly: Optional[List[str]]


class RevenueCatProductConfig(BaseModel):
    premium: Optional[RevenueCatSubscription]
    pro: Optional[RevenueCatSubscription]


class MobilePaymentConfig(BaseModel):
    api_key: Optional[str]
    base_url: Optional[str]
    product: RevenueCatProductConfig


class PaymentConfig(BaseModel):
    stripe: StripeConfig
    mobile: MobilePaymentConfig


class FormWorkflowLLMConfig(BaseModel):
    primary_model: str
    secondary_model: str
    secondary_api_key: str
    primary_api_key: str
    max_llm_extraction_workers: int = 4


class FormWorkflowFormAutofillConfig(BaseModel):
    max_autofill_workers: int = 4
    rag_api_key: Optional[str] = None
    rag_base_url: Optional[str] = None
    autofill_model: Optional[str] = None
    autofill_api_key: Optional[str] = None


class FormWorkflowFieldDetectionConfig(BaseModel):
    models: List[str]
    model_weights: List[float]
    conf_threshold: float = 0.3
    iou_threshold: float = 0.45
    filter_iou_threshold: float = 0.1
    overlap_threshold: float = 10.0
    ensemble_iou_threshold: float = 0.3
    length_priority_factor: float = 0.5
    confidence_factor: float = 0.7
    area_factor: float = 0.2
    expand_overlapping: bool = False
    device: str = 'cpu'
    dpi: int = 300
    remove_invalid_bbox: bool = True
    non_pymupdf_threshold: float = 30.0
    use_dual_llm_validation: bool = True
    max_validation_workers: int = 2
    max_page_workers: int = 10


class FormWorkflowFormFillerConfig(BaseModel):
    font_name: str = "Helv"
    font_size: int = 10
    font_color: List[int | float] = [0, 0, 0]


class FormWorkflowConfig(BaseModel):
    llm: FormWorkflowLLMConfig
    field_detection: FormWorkflowFieldDetectionConfig
    form_filler: FormWorkflowFormFillerConfig
    form_autofill: FormWorkflowFormAutofillConfig


class Config(BaseModel):
    mongo: MongoConfig
    auth: AuthConfig
    client: ClientConfig
    plans: PlanConfig
    models: Optional[ModelConfig]
    payment: PaymentConfig
    form_workflow: Optional[FormWorkflowConfig] = None


def get_config(config_file_name: str = "config.yaml"):
    # Load YAML configuration file
    env_file_name = ".env"
    config_file_name = config_file_name

    if os.environ.get("DEV"):
        env_file_name = ".env.dev"

    current_path = os.path.dirname(os.path.abspath(__file__))
    dotenv_path = os.path.join(current_path, env_file_name)

    if os.path.exists(dotenv_path):
        load_dotenv(dotenv_path)

    if os.environ.get("STAGING") or os.environ.get("DEV"):
        config_file_name = "config.dev.yaml"

    yaml.SafeLoader.add_constructor("!ENV", env_constructor)
    config_path = os.path.join(current_path, config_file_name)

    with open(config_path, "r") as file:
        config_dict = yaml.safe_load(file)

    # Convert to Pydantic model
    config = Config(**config_dict)
    return config


CONFIG = get_config()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ZOTERO_KEY = os.environ.get("ZOTERO_KEY")
ZOTERO_SECRET = os.environ.get("ZOTERO_SECRET")
SEMANTIC_SCHOLAR_API_KEY = os.environ.get('SEMANTIC_SCHOLAR_API_KEY')
AZURE_OPENAI_API_TYPE = os.environ.get('AZURE_OPENAI_API_TYPE')
AZURE_OPENAI_API_KEY = os.environ.get('AZURE_OPENAI_API_KEY')
AZURE_OPENAI_API_BASE = os.environ.get('AZURE_OPENAI_API_BASE')
AZURE_OPENAI_API_VERSION = os.environ.get('AZURE_OPENAI_API_VERSION')
AZURE_DEPLOYMENT_GPT4 = os.environ.get('AZURE_DEPLOYMENT_GPT4')
AZURE_DEPLOYMENT_GPT3 = "ayp_gpt_3_5"
CHURN_API_KEY = os.environ.get("CHURN_API_KEY")
STRIPE_WEBHOOK_SECRET = (
    "whsec_zCYkRZXdutZGsQACGJ32IWQb43Mu9Pqk" if os.environ.get("STAGING") else os.environ.get("STRIPE_WEBHOOK_SECRET")
)

DIPPER_API_KEY = os.environ.get('DIPPER_API_KEY')
DIPPER_URL = os.environ.get('DIPPER_URL')
ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY')
SORO_API_KEY = os.environ.get('SORO_API_KEY')
SORO_URL = os.environ.get('SORO_URL')
MISTRAL_BYPASS_API_KEY = os.environ.get('MISTRAL_BYPASS_API_KEY')

# S3 configuration
AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY')
AWS_S3_BUCKET_NAME = os.environ.get('AWS_S3_BUCKET_NAME')
AWS_REGION_NAME = os.environ.get('AWS_REGION_NAME')

REVENUE_CAT_SECRET = os.environ.get("REVENUE_CAT_SECRET")

BROKER_URL = os.environ.get("BROKER_URL")
HF_TOKEN = os.environ.get("HF_TOKEN")
HF_REPO_ID = os.environ.get("HF_REPO_ID")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
INTERNAL_SERVER_SECRET = os.environ.get("INTERNAL_SERVER_SECRET")
FORM_FILLER_BASE_URL = os.environ.get("FORM_FILLER_BASE_URL", "http://127.0.0.1:5100")
QDRANT_HOST = os.environ.get("QDRANT_HOST")
QDRANT_API_KEY = os.environ.get("QDRANT_API_KEY")
LEMON_SQUEEZY_SECRET = os.environ.get("LEMON_WEBHOOK_SECRET")
CURRENT_VECTOR_STORE = "AskingPDF"
AGENT_LABEL="Askyourpdf"
