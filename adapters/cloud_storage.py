from io import BytesIO
from typing import List, Optional, Union
from config import (
    AWS_ACCESS_KEY_ID,
    AWS_REGION_NAME,
    AWS_S3_BUCKET_NAME,
    AWS_SECRET_ACCESS_KEY,
)
import boto3
from botocore.exceptions import NoCredentialsError


class CloudStorage:
    def upload_file(self, file: Union[bytes, BytesIO], key: str, bucket_name: str = AWS_S3_BUCKET_NAME) -> str:
        pass

    def download_file(self, key: str, bucket_name: str = AWS_S3_BUCKET_NAME) -> BytesIO:
        pass

    def presign_url(self, key: str, bucket_name: str = AWS_S3_BUCKET_NAME, expires_in: int = 3600) -> str:
        pass

    def download_folder(self, folder_key: str, local_path: str, bucket_name: str = AWS_S3_BUCKET_NAME) -> None:
        pass

    def delete_file(self, file_key: str, bucket_name: str = AWS_S3_BUCKET_NAME) -> bool:
        pass

    def delete_folder(self, folder_key: str, bucket_name: str = AWS_S3_BUCKET_NAME) -> bool:
        pass


class S3Storage(CloudStorage):
    def __init__(
        self,
        region_name: str = AWS_REGION_NAME,
        aws_access_key_id: str = AWS_ACCESS_KEY_ID,
        aws_secret_access_key: str = AWS_SECRET_ACCESS_KEY,
    ):
        self.client = boto3.client(
            's3',
            region_name=region_name,
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
        )

    def upload_file(self, file: Union[bytes, BytesIO], key: str, bucket_name: str = AWS_S3_BUCKET_NAME):
        try:
            if isinstance(file, bytes):
                file = BytesIO(file)
            self.client.upload_fileobj(file, bucket_name, key)
        except NoCredentialsError:
            raise Exception("AWS credentials not available")
        except Exception as e:
            raise Exception(f"Error uploading file to S3: {str(e)}")
        return key

    def download_file(self, key: str, bucket_name: str = AWS_S3_BUCKET_NAME) -> BytesIO:
        try:
            file_obj = BytesIO()
            self.client.download_fileobj(bucket_name, key, file_obj)
            file_obj.seek(0)
            return file_obj
        except NoCredentialsError:
            raise Exception("AWS credentials not available")
        except Exception as e:
            raise Exception(f"Error downloading file from S3: {str(e)}")

    def presign_url(self, key: str, bucket_name: str = AWS_S3_BUCKET_NAME, expires_in: int = 3600) -> str:
        return self.client.generate_presigned_url(
            'get_object', Params={'Bucket': bucket_name, 'Key': key}, ExpiresIn=expires_in
        )

    def download_folder(
        self,
        folder_key: str,
        local_path: str,
        bucket_name: str = AWS_S3_BUCKET_NAME,
        exclude_paths: Optional[List[str]] = None,
    ) -> None:
        """Download entire folder from S3 to local path using existing download_file method."""
        try:
            from pathlib import Path

            if not folder_key.endswith('/'):
                folder_key += '/'

            Path(local_path).mkdir(parents=True, exist_ok=True)
            paginator = self.client.get_paginator('list_objects_v2')
            pages = paginator.paginate(Bucket=bucket_name, Prefix=folder_key)

            for page in pages:
                if 'Contents' in page:
                    for obj in page['Contents']:
                        # Get the object key
                        object_key = obj['Key']

                        # Skip if it's the folder itself (ends with /)
                        if object_key.endswith('/'):
                            continue

                        # Calculate local file path
                        relative_path = object_key[len(folder_key) :]
                        local_file_path = Path(local_path) / relative_path

                        if exclude_paths and any(exclude_path in relative_path for exclude_path in exclude_paths):
                            continue

                        # Create parent directories if they don't exist
                        local_file_path.parent.mkdir(parents=True, exist_ok=True)

                        # Use existing download_file method and save to local path
                        file_content = self.download_file(object_key, bucket_name)
                        with open(local_file_path, 'wb') as f:
                            f.write(file_content.getvalue())

        except Exception as e:
            raise Exception(f"Error downloading folder from S3: {str(e)}")

    def delete_file(self, file_key: str, bucket_name: str = AWS_S3_BUCKET_NAME) -> bool:
        try:
            res = self.client.delete_object(Bucket=bucket_name, Key=file_key)
            return True
        except Exception as e:
            return False

    def delete_folder(self, folder_key: str, bucket_name: str = AWS_S3_BUCKET_NAME) -> bool:
        """Delete entire folder from S3 by deleting all objects with the folder prefix."""
        try:
            if not folder_key.endswith('/'):
                folder_key += '/'

            # List all objects with the folder prefix
            paginator = self.client.get_paginator('list_objects_v2')
            pages = paginator.paginate(Bucket=bucket_name, Prefix=folder_key)

            # Collect all object keys to delete
            objects_to_delete = []
            for page in pages:
                if 'Contents' in page:
                    for obj in page['Contents']:
                        objects_to_delete.append({'Key': obj['Key']})

            # Delete objects in batches (S3 allows up to 1000 objects per delete request)
            if objects_to_delete:
                for i in range(0, len(objects_to_delete), 1000):
                    batch = objects_to_delete[i : i + 1000]
                    self.client.delete_objects(Bucket=bucket_name, Delete={'Objects': batch})

            return True
        except Exception as e:
            raise Exception(f"Error deleting folder from S3: {str(e)}")
