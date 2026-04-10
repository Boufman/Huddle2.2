# backend/storage.py
"""
Storage abstraction layer - supports both S3 and MongoDB fallback
"""
import boto3
from botocore.exceptions import ClientError
import base64
import logging
from typing import Optional, Tuple
from io import BytesIO
from datetime import datetime, timedelta
import uuid

from config import (
    USE_S3_STORAGE,
    AWS_ACCESS_KEY_ID,
    AWS_SECRET_ACCESS_KEY,
    AWS_REGION,
    S3_BUCKET_NAME,
)

logger = logging.getLogger(__name__)


class StorageService:
    """
    Unified storage service that automatically chooses between S3 and MongoDB
    based on configuration.
    """

    def __init__(self, db=None):
        self.db = db
        self.use_s3 = USE_S3_STORAGE

        if self.use_s3:
            try:
                self.s3_client = boto3.client(
                    's3',
                    aws_access_key_id=AWS_ACCESS_KEY_ID,
                    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
                    region_name=AWS_REGION,
                )
                logger.info(f"✅ S3 storage initialized: {S3_BUCKET_NAME}")
            except Exception as e:
                logger.warning(f"⚠️ S3 initialization failed, falling back to MongoDB: {e}")
                self.use_s3 = False
        else:
            logger.info("📦 Using MongoDB for file storage (S3 not configured)")

    async def upload_photo(
        self,
        file_data: bytes,
        filename: str,
        work_order_id: str,
        user_id: str,
        content_type: str = "image/jpeg"
    ) -> Tuple[str, str]:
        """
        Upload photo and return (photo_id, url_or_base64)

        Returns:
            - If S3: (photo_id, s3_url)
            - If MongoDB: (photo_id, base64_data_uri)
        """
        photo_id = str(uuid.uuid4())

        if self.use_s3:
            return await self._upload_to_s3(
                photo_id, file_data, filename, work_order_id, user_id, content_type
            )
        else:
            return await self._upload_to_mongodb(
                photo_id, file_data, filename, work_order_id, user_id
            )

    async def _upload_to_s3(
        self,
        photo_id: str,
        file_data: bytes,
        filename: str,
        work_order_id: str,
        user_id: str,
        content_type: str
    ) -> Tuple[str, str]:
        """Upload to S3 and return signed URL."""
        try:
            # Organize files by user/work_order for better S3 structure
            s3_key = f"photos/{user_id}/{work_order_id}/{photo_id}_{filename}"

            self.s3_client.put_object(
                Bucket=S3_BUCKET_NAME,
                Key=s3_key,
                Body=file_data,
                ContentType=content_type,
                Metadata={
                    'photo_id': photo_id,
                    'work_order_id': work_order_id,
                    'user_id': user_id,
                    'original_filename': filename,
                }
            )

            # Generate signed URL (valid for 7 days)
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': S3_BUCKET_NAME, 'Key': s3_key},
                ExpiresIn=7 * 24 * 3600  # 7 days
            )

            # Store metadata in MongoDB
            if self.db:
                await self.db.photos.insert_one({
                    "id": photo_id,
                    "work_order_id": work_order_id,
                    "user_id": user_id,
                    "filename": filename,
                    "storage_type": "s3",
                    "s3_key": s3_key,
                    "s3_bucket": S3_BUCKET_NAME,
                    "content_type": content_type,
                    "size_bytes": len(file_data),
                    "uploaded_at": datetime.utcnow().isoformat() + "Z",
                })

            logger.info(f"✅ Photo {photo_id} uploaded to S3: {s3_key}")
            return photo_id, url

        except ClientError as e:
            logger.error(f"❌ S3 upload failed: {e}")
            # Fallback to MongoDB on S3 failure
            return await self._upload_to_mongodb(
                photo_id, file_data, filename, work_order_id, user_id
            )

    async def _upload_to_mongodb(
        self,
        photo_id: str,
        file_data: bytes,
        filename: str,
        work_order_id: str,
        user_id: str
    ) -> Tuple[str, str]:
        """Upload to MongoDB (base64 encoding)."""
        base64_data = base64.b64encode(file_data).decode("utf-8")

        if self.db:
            await self.db.photos.insert_one({
                "id": photo_id,
                "work_order_id": work_order_id,
                "user_id": user_id,
                "filename": filename,
                "storage_type": "mongodb",
                "data": base64_data,
                "size_bytes": len(file_data),
                "uploaded_at": datetime.utcnow().isoformat() + "Z",
            })

        logger.info(f"📦 Photo {photo_id} uploaded to MongoDB (base64)")
        return photo_id, f"data:image/jpeg;base64,{base64_data}"

    async def get_photo(self, photo_id: str, user_id: str) -> Optional[dict]:
        """
        Retrieve photo metadata and URL/data.

        Returns:
            {
                "photo_id": str,
                "filename": str,
                "url": str (S3 signed URL or base64 data URI),
                "storage_type": "s3" | "mongodb"
            }
        """
        if not self.db:
            return None

        photo = await self.db.photos.find_one(
            {"id": photo_id, "user_id": user_id},
            {"_id": 0}
        )

        if not photo:
            return None

        if photo.get("storage_type") == "s3":
            # Generate fresh signed URL
            try:
                url = self.s3_client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': photo['s3_bucket'], 'Key': photo['s3_key']},
                    ExpiresIn=3600  # 1 hour
                )
                return {
                    "photo_id": photo_id,
                    "filename": photo["filename"],
                    "url": url,
                    "storage_type": "s3",
                }
            except Exception as e:
                logger.error(f"❌ Failed to generate S3 URL for {photo_id}: {e}")
                return None
        else:
            # MongoDB storage - return base64 data
            return {
                "photo_id": photo_id,
                "filename": photo["filename"],
                "url": f"data:image/jpeg;base64,{photo['data']}",
                "storage_type": "mongodb",
            }

    async def delete_photo(self, photo_id: str, user_id: str) -> bool:
        """Delete photo from storage and database."""
        if not self.db:
            return False

        photo = await self.db.photos.find_one(
            {"id": photo_id, "user_id": user_id},
            {"_id": 0}
        )

        if not photo:
            return False

        # Delete from S3 if applicable
        if photo.get("storage_type") == "s3" and self.use_s3:
            try:
                self.s3_client.delete_object(
                    Bucket=photo['s3_bucket'],
                    Key=photo['s3_key']
                )
                logger.info(f"🗑️ Deleted S3 object: {photo['s3_key']}")
            except Exception as e:
                logger.error(f"⚠️ S3 deletion failed for {photo_id}: {e}")

        # Delete metadata from MongoDB
        result = await self.db.photos.delete_one({"id": photo_id, "user_id": user_id})
        return result.deleted_count > 0

    async def upload_voice_note(
        self,
        file_data: bytes,
        user_id: str,
        transcript: str = "",
        content_type: str = "audio/webm"
    ) -> Tuple[str, str]:
        """Upload voice note (similar to photos)."""
        note_id = str(uuid.uuid4())

        if self.use_s3:
            try:
                s3_key = f"voice/{user_id}/{note_id}.webm"

                self.s3_client.put_object(
                    Bucket=S3_BUCKET_NAME,
                    Key=s3_key,
                    Body=file_data,
                    ContentType=content_type,
                    Metadata={
                        'note_id': note_id,
                        'user_id': user_id,
                    }
                )

                url = self.s3_client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': S3_BUCKET_NAME, 'Key': s3_key},
                    ExpiresIn=7 * 24 * 3600
                )

                if self.db:
                    await self.db.voice_notes.insert_one({
                        "id": note_id,
                        "user_id": user_id,
                        "storage_type": "s3",
                        "s3_key": s3_key,
                        "transcript": transcript,
                        "created_at": datetime.utcnow().isoformat() + "Z",
                    })

                return note_id, url
            except Exception as e:
                logger.error(f"❌ S3 voice upload failed: {e}")

        # Fallback to MongoDB
        base64_data = base64.b64encode(file_data).decode("utf-8")
        if self.db:
            await self.db.voice_notes.insert_one({
                "id": note_id,
                "user_id": user_id,
                "storage_type": "mongodb",
                "data": base64_data,
                "transcript": transcript,
                "created_at": datetime.utcnow().isoformat() + "Z",
            })

        return note_id, f"data:{content_type};base64,{base64_data}"
