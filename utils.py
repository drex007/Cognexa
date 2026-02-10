import hashlib
import hmac
import os
import random
import re
from typing import Tuple
import uuid
from functools import wraps

from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from bson import ObjectId
from fastapi import HTTPException
from requests import RequestException
from starlette.websockets import WebSocket
from fastapi_users.jwt import SecretType, generate_jwt
from common import PASSWORD_MIN_LENGTH, PASSWORD_MAX_LENGTH, PASSWORD_CHARS
from datetime import datetime


def fetch_url_content(url: str):
    url = url.strip()
    user_agents = [
        # Chrome on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
        # Firefox on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:119.0) Gecko/20100101 Firefox/119.0",
        # Edge on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
        # Safari on macOS
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
        # Chrome on macOS
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    ]

    random_user_agent = random.choice(user_agents)
    headers = {
        "User-Agent": random_user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "sec-ch-ua": "\"Not_A Brand\";v=\"8\", \"Chromium\";v=\"120\", \"Google Chrome\";v=\"120\"",
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": "\"Windows\"",
        "Cache-Control": "max-age=0",
    }

    if "sciencedirect.com" in url:
        headers["Referer"] = "https://www.google.com/"
        cookies = {"ScienceDirect_Session": "true"}
    elif "researchgate.net" in url:
        headers["Referer"] = "https://www.google.com/search?q=" + url.replace("https://www.researchgate.net/", "")
        cookies = {}
    else:
        cookies = {}

    try:
        from urllib.parse import urlparse
        from fastapi import HTTPException

        response = requests.get(url, headers=headers, cookies=cookies, timeout=45.0, allow_redirects=True)
        if response.status_code == 404:
            parsed_url = urlparse(url)
            if '%20' in parsed_url.path or ' ' in parsed_url.path:
                cleaned_path = parsed_url.path.replace('%20', '').replace(' ', '')
                cleaned_url = parsed_url._replace(path=cleaned_path).geturl()
                response = requests.get(
                    cleaned_url, headers=headers, cookies=cookies, timeout=45.0, allow_redirects=True
                )

        if "unsupported_browser" in str(response.url):
            raise HTTPException(
                status_code=400,
                detail="This website detected our request as coming from an unsupported browser. "
                "You may need to manually download this paper.",
            )

        if response.status_code != 200:
            raise HTTPException(status_code=400, detail=f'Failed to fetch the URL: Status code {response.status_code}')

        return response
    except requests.RequestException as e:
        raise HTTPException(status_code=400, detail=f'Error fetching URL: {str(e)}')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f'Unexpected error: {str(e)}')


def get_file_extension_from_url(content_type: str) -> str:
    """
    Get the file extension of a URL.
    """
    mime_to_extension = {
        'application/pdf': '.pdf',
        'text/plain': '.txt',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation': '.pptx',
        'application/vnd.ms-powerpoint': '.ppt',
        'application/msword': '.doc',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
        'text/html': '.html',
        'image/jpeg': '.jpg',
        'image/jpg': '.jpg',
        'image/png': '.png',
        'image/gif': '.gif',
        'image/bmp': '.bmp',
        'image/tiff': '.tiff',
        'image/webp': '.webp',
    }

    for mime, ext in mime_to_extension.items():
        if mime in content_type:
            return ext

    if 'html' in content_type or 'text/html' in content_type:
        return '.html'
    elif 'text' in content_type:
        return '.txt'
    elif 'pdf' in content_type:
        return '.pdf'
    elif 'image' in content_type:
        # Try to extract image type from content type
        if 'jpeg' in content_type or 'jpg' in content_type:
            return '.jpg'
        elif 'png' in content_type:
            return '.png'
        elif 'gif' in content_type:
            return '.gif'
        elif 'bmp' in content_type:
            return '.bmp'
        elif 'tiff' in content_type:
            return '.tiff'
        elif 'webp' in content_type:
            return '.webp'
        else:
            return '.jpg'  # Default to jpg for unknown image types
    else:
        return '.html'


def get_file_details(url: str) -> Tuple[bytes, str, str, str]:
    response = fetch_url_content(url)
    response.raise_for_status()

    content_type = response.headers.get('content-type', '').lower()
    allowed_types = {
        'application/pdf',
        'text/plain',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'application/vnd.ms-powerpoint',
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'text/html',
        'image/jpeg',
        'image/jpg',
        'image/png',
        'image/gif',
        'image/bmp',
        'image/tiff',
        'image/webp',
    }

    if not any(mime_type in content_type for mime_type in allowed_types):
        raise ValueError(
            "Invalid file format. Supported formats are PDF, TXT, PPT, PPTX, DOC, DOCX, HTML, JPG, JPEG, PNG, GIF, BMP, TIFF, WEBP"
        )

    file_contents = response.content
    content_disposition = response.headers.get('content-disposition')
    if content_disposition and 'filename=' in content_disposition:
        filename = re.findall("filename=(.+)", content_disposition)[0].strip('"')
    else:
        filename = url.split('/')[-1] or 'document'

    extension = get_file_extension_from_url(content_type)
    if not filename.lower().endswith(extension):
        filename = filename.split('.')[0] + extension

    return file_contents, filename, extension, content_type


def check_password(v: str) -> str:
    if " " in v:
        raise ValueError("password contains space")
    if len(v) < PASSWORD_MIN_LENGTH or len(v) > PASSWORD_MAX_LENGTH:
        raise ValueError("password length should be between 6 and 32 characters")
    for letter in v:
        if letter not in PASSWORD_CHARS:
            raise ValueError("password contains special characters")
    return v


def env_constructor(loader, node):
    value = loader.construct_scalar(node)
    return os.getenv(value)


def integer_date_to_iso(ts: int) -> str:
    return datetime.utcfromtimestamp(ts).isoformat()


def generate_unique_id() -> str:
    """
    Generate a unique ID to use as the document ID.

    Returns:
        str: A unique ID.
    """
    return str(uuid.uuid4())


def before_sentry_send(event, hint):
    from httpx_oauth.oauth2 import GetAccessTokenError

    if 'exc_info' in hint:
        exc_type, exc_value, tb = hint['exc_info']

        if isinstance(exc_value, GetAccessTokenError):
            return None
    return event


def get_file_extension(file_name: str) -> str:
    """
    Get the file extension of a file based on its file name.

    Args:
    file_name (str): The name of the file.

    Returns:
    str: The file extension, including the leading dot (e.g., '.txt').
    """
    # Extract the file extension using the os.path.splitext() function
    _, file_extension = os.path.splitext(file_name)
    return file_extension.lower()


def convert_to_objectid(func):
    @wraps(func)
    async def wrapper(self, id, *args, **kwargs):
        if isinstance(id, str):
            id = ObjectId(id)
        return await func(self, id, *args, **kwargs)

    return wrapper


async def validate_request_signature(request, secret):
    signature = request.headers.get('X-Signature')
    _secret = bytes(secret.encode())

    body = await request.body()
    digest = hmac.new(_secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, signature)


def convert_to_megabyte(file_size: int) -> float:
    return file_size // (1024 * 1024)


def get_cookie_websocket(websocket: WebSocket, key: str) -> str:
    cookies = websocket.headers.get("cookie")
    if cookies:
        cookie_dict = {}

        for item in cookies.split(";"):
            k, v = item.strip().split("=")
            cookie_dict[k] = v

        # Extract the token from the cookies
        token = cookie_dict.get(key)
        return token


def remove_file(file_path: str) -> None:
    if os.path.exists(file_path):
        os.remove(file_path)


def download_without_threads(url, timeout=10, header=None):
    try:
        response = requests.get(url, stream=True, timeout=timeout)

        # Check for the PDF signature in the first 4 bytes of the content.
        if not header and response.content[:4] != b'%PDF':
            print("Invalid file format. Only PDF files can be downloaded.")
            raise HTTPException(status_code=415, detail="Invalid file format. Only PDF files can be downloaded.")

        return response.content
    except Exception as e:
        print(f"Error occurred during downloading the file without threads: {e}")
        raise HTTPException(
            status_code=415,
            detail="Invalid file format. Only PDF files can be downloaded, ensure your URL leads to a " "PDF file.",
        )


def download_chunk(url, start, end, timeout=10):
    try:
        headers = {'Range': f'bytes={start}-{end}', 'Accept-Encoding': 'identity'}
        response = requests.get(url, headers=headers, stream=True, timeout=timeout)
        response.raise_for_status()  # Raises stored HTTPError, if one occurred.

        # Check for the PDF signature in the first 4 bytes of the first chunk.
        if start == 0 and response.content[:4] != b'%PDF':
            print("Invalid file format. Only PDF files can be downloaded.")
            return None

        return start, response.content
    except requests.exceptions.RequestException as e:
        print(f"Request error occurred during downloading chunk [start: {start}, end: {end}]: {e}")
    except Exception as e:
        print(f"Error occurred during downloading chunk [start: {start}, end: {end}]: {e}")
    return None


def download_file(url, num_threads=8, timeout=10, header=None):
    try:
        response = requests.head(url, timeout=timeout, headers=header)
        response.raise_for_status()  # Raises stored HTTPError, if one occurred.
    except RequestException as e:
        print(f"Failed to get HEAD request for URL '{url}': {e}")
        raise HTTPException(status_code=404, detail="Failed to get HEAD request")

    if 'content-length' not in response.headers:
        print("'content-length' header is not available. Downloading without using threads.")
        return download_without_threads(url, timeout, header)

    file_size = int(response.headers['content-length'])
    chunk_size = file_size // num_threads

    # Using ThreadPoolExecutor to manage threads
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = {
            executor.submit(
                download_chunk,
                url,
                i * chunk_size,
                (i + 1) * chunk_size - 1 if i < num_threads - 1 else file_size - 1,
                timeout,
            ): i
            for i in range(num_threads)
        }

        content_chunks = [None] * num_threads
        for future in as_completed(futures):
            i = futures[future]
            try:
                content_chunks[i] = future.result()
            except Exception as e:
                print(f"Failed to download chunk {i} due to error: {e}")
                content_chunks[i] = None

    valid_chunks = [chunk for chunk in content_chunks if chunk is not None]
    if not valid_chunks:
        print("Failed to download any chunks of the file.")
        raise HTTPException(status_code=408, detail={'error': 'Failed to download file'})

    content = b''.join(chunk[1] for chunk in sorted(valid_chunks))

    return content


def generate_code(secret: SecretType, user_id: str, audience: list[str], lifetime_seconds: int = 3600) -> str:
    data = {"sub": user_id, "aud": audience}
    return generate_jwt(data, secret, lifetime_seconds)


def is_image_file(extension: str) -> bool:
    """Check if the file extension is an image format."""
    image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'}
    return extension.lower() in image_extensions


def compute_file_hash(file_content: bytes) -> str:
    """Compute SHA256 hash of file content for duplicate detection.

    Args:
        file_content: The raw bytes of the file

    Returns:
        The SHA256 hash as a hexadecimal string
    """
    return hashlib.sha256(file_content).hexdigest()


def sha256_hash(input: str):
    hash_object = hashlib.sha256()
    hash_object.update(input.encode('utf-8'))  # assuming input is a string
    return hash_object.hexdigest()
