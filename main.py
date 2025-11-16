import socket
import mimetypes
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
from datetime import datetime
from multiprocessing import Process
import json
import logging
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

# Налаштування логування
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

HTTP_PORT = 3000
SOCKET_PORT = 5000
SOCKET_HOST = '0.0.0.0'


class HTTPHandler(BaseHTTPRequestHandler):
    """Обробник HTTP-запитів"""
    
    def do_GET(self):
        """Обробка GET-запитів"""
        parsed_url = urlparse(self.path)
        
        if parsed_url.path == '/':
            self.send_html('index.html')
        elif parsed_url.path == '/message':
            self.send_html('message.html')
        elif parsed_url.path == '/style.css':
            self.send_static('style.css', 'text/css')
        elif parsed_url.path == '/logo.png':
            self.send_static('logo.png', 'image/png')
        else:
            self.send_html('error.html', 404)
    
    def do_POST(self):
        """Обробка POST-запитів"""
        if self.path == '/message':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            # Парсимо дані форми
            data_dict = parse_qs(post_data)
            username = data_dict.get('username', [''])[0]
            message = data_dict.get('message', [''])[0]
            
            # Відправляємо дані на Socket-сервер
            try:
                data_to_send = json.dumps({
                    'username': username,
                    'message': message
                }).encode('utf-8')
                
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.sendto(data_to_send, ('localhost', SOCKET_PORT))
                sock.close()
                
                logging.info(f"Дані відправлено на Socket-сервер: {username}")
            except Exception as e:
                logging.error(f"Помилка відправки на Socket-сервер: {e}")
            
            # Перенаправлення назад на сторінку з повідомленням
            self.send_response(302)
            self.send_header('Location', '/message')
            self.end_headers()
        else:
            self.send_html('error.html', 404)
    
    def send_html(self, filename, status=200):
        """Відправка HTML-файлу"""
        try:
            with open(filename, 'rb') as f:
                content = f.read()
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_response(404)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(b'<h1>404 Not Found</h1>')
    
    def send_static(self, filename, content_type):
        """Відправка статичних файлів"""
        try:
            with open(filename, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_html('error.html', 404)


def run_http_server():
    """Запуск HTTP-сервера"""
    server = HTTPServer(('0.0.0.0', HTTP_PORT), HTTPHandler)
    logging.info(f'HTTP-сервер запущено на порту {HTTP_PORT}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logging.info('HTTP-сервер зупинено')
        server.server_close()


def run_socket_server():
    """Запуск Socket-сервера (UDP)"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((SOCKET_HOST, SOCKET_PORT))
    logging.info(f'Socket-сервер запущено на порту {SOCKET_PORT}')
    
    # Підключення до MongoDB
    try:
        client = MongoClient('mongodb://mongodb:27017/', serverSelectionTimeoutMS=5000)
        client.admin.command('ping')
        db = client.messages_db
        collection = db.messages
        logging.info('Підключено до MongoDB')
    except ConnectionFailure as e:
        logging.error(f'Не вдалося підключитися до MongoDB: {e}')
        return
    
    try:
        while True:
            data, addr = sock.recvfrom(1024)
            logging.info(f'Отримано дані від {addr}')
            
            try:
                # Декодуємо JSON
                message_data = json.loads(data.decode('utf-8'))
                
                # Додаємо час отримання
                document = {
                    'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f'),
                    'username': message_data.get('username', ''),
                    'message': message_data.get('message', '')
                }
                
                # Зберігаємо в MongoDB
                collection.insert_one(document)
                logging.info(f'Повідомлення збережено: {document}')
                
            except json.JSONDecodeError as e:
                logging.error(f'Помилка декодування JSON: {e}')
            except Exception as e:
                logging.error(f'Помилка обробки повідомлення: {e}')
                
    except KeyboardInterrupt:
        logging.info('Socket-сервер зупинено')
    finally:
        sock.close()
        client.close()


if __name__ == '__main__':
    # Запускаємо HTTP-сервер та Socket-сервер у різних процесах
    http_process = Process(target=run_http_server)
    socket_process = Process(target=run_socket_server)
    
    http_process.start()
    socket_process.start()
    
    try:
        http_process.join()
        socket_process.join()
    except KeyboardInterrupt:
        logging.info('Зупинка серверів...')
        http_process.terminate()
        socket_process.terminate()
        http_process.join()
        socket_process.join()