# Використовуємо офіційний Python образ
FROM python:3.11-slim

# Встановлюємо робочу директорію
WORKDIR /app

# Копіюємо файл залежностей
COPY requirements.txt .

# Встановлюємо залежності
RUN pip install --no-cache-dir -r requirements.txt

# Копіюємо всі файли додатку
COPY . .

# Відкриваємо порти
EXPOSE 3000 5000

# Запускаємо додаток
CMD ["python", "main.py"]