import json
from pymongo import MongoClient
from datetime import datetime
from pymongo.server_api import ServerApi
from dotenv import load_dotenv
import os

load_dotenv()



uri = os.getenv("MONGODB_URL")
try:
    # Khuyến nghị thêm ServerApi('1') khi dùng Atlas để đảm bảo tính ổn định của API
    client = MongoClient(uri, server_api=ServerApi('1'))
    
    # Gửi một lệnh 'ping' để kiểm tra xem đã kết nối thành công chưa
    client.admin.command('ping')
    print("Ping thành công! Bạn đã kết nối với MongoDB Atlas thành công.")
    
except Exception as e:
    print(f"Không thể kết nối tới MongoDB Atlas. Lỗi: {e}")
    
    
    
# client = MongoClient("mongodb://localhost:27017/")
db = client["VinUni-Study-app"] 

for filename in os.listdir("."):
    if filename.endswith(".json"):
        collection_name = os.path.splitext(filename)[0]
        collection = db[collection_name]

        with open(filename, 'r', encoding='utf-8') as file:
            data = json.load(file)

        if isinstance(data, dict):
            data = [data]

        # Xử lý định dạng ngày tháng trước khi chèn
        for item in data:
            # Danh sách các trường cần chuyển thành Date trong MongoDB
            date_fields = ["created_at", "updated_at", "last_login_at"]
            
            for field in date_fields:
                if field in item and isinstance(item[field], str):
                    time_string = item[field].replace("Z", "")
                    item[field] = datetime.fromisoformat(time_string)

        # Đẩy dữ liệu vào MongoDB
        try:
            # Dùng insert_many để chèn nhiều document cùng lúc
            result = collection.insert_many(data)
            print(f"Thành công! Đã chèn {len(result.inserted_ids)} bản ghi vào database.")
        except Exception as e:
            print(f"Có lỗi xảy ra: {e}")