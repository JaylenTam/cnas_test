import oss2
import os
from datetime import datetime
import uuid


class OSSHandler:
    def __init__(self):
        #在这里加入oss的参数

        # 初始化OSS客户端
        self.auth = oss2.Auth(self.access_key_id, self.access_key_secret)
        self.bucket = oss2.Bucket(self.auth, f'https://{self.endpoint}', self.bucket_name)

    def upload_file(self, file_path):
        """上传文件到OSS"""
        try:
            filename = os.path.basename(file_path)
            unique_filename = f"{uuid.uuid4()}_{filename}"

            # 上传文件
            with open(file_path, 'rb') as f:
                self.bucket.put_object(unique_filename, f)

            # 返回文件URL
            url = f"https://{self.bucket_name}.{self.endpoint}/{unique_filename}"
            return url

        except Exception as e:
            raise Exception(f"OSS上传失败: {str(e)}")

    def delete_file(self, object_key):
        """从OSS删除文件"""
        try:
            self.bucket.delete_object(object_key)
            return True
        except:
            return False