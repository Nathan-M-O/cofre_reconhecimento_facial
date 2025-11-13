import requests
import cv2
import os
import time

class FaceAPIClient:
    def __init__(self, base_url="http://localhost:5000"):
        self.base_url = base_url
        self.timeout = 120
    
    def test_connection(self):
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def register_face(self, image_path, nome, email="", nivel_seguranca=1):
        try:
            with open(image_path, 'rb') as file:
                files = {'file': file}
                data = {
                    'nome': nome,
                    'email': email,
                    'nivel_seguranca': str(nivel_seguranca)
                }
                
                print("🔄 Enviando para cadastro...")
                response = requests.post(
                    f"{self.base_url}/face/register",
                    files=files,
                    data=data,
                    timeout=self.timeout 
                )
                
            return response.json()
        except Exception as e:
            return {'error': str(e)}
    
    def recognize_face(self, image_path):
        try:
            with open(image_path, 'rb') as file:
                files = {'file': file}
                print("🔄 Enviando para reconhecimento...")
                response = requests.post(
                    f"{self.base_url}/face/recognize",
                    files=files,
                    timeout=self.timeout 
                )
                
            return response.json()
        except Exception as e:
            return {'error': str(e)}
    
    def capture_photo(self, save_path="temp_capture.jpg"):
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            return None
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        time.sleep(2) 
        
        ret, frame = cap.read()
        cap.release()
        
        if ret:
            cv2.imwrite(save_path, frame)
            print("✅ Foto capturada!")
            return save_path
        return None

if __name__ == "__main__":
    client = FaceAPIClient()
    
    if client.test_connection():
        print("✅ API está online!")
    else:
        print("❌ API offline - Execute o servidor primeiro")