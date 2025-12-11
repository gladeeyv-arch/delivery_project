# 🚀 ExpressDelivery - Система управления доставкой

![Python](https://img.shields.io/badge/Python-3.9-blue)
![Flask](https://img.shields.io/badge/Flask-2.3-green)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-13-blue)
![Docker](https://img.shields.io/badge/Docker-Enabled-success)

Учебный проект системы управления доставкой товаров, разработанный в рамках курса по информационным системам.

## 📋 Оглавление

- [О проекте](#о-проекте)
- [Функциональность](#функциональность)
- [Архитектура](#архитектура)
- [Установка и запуск](#установка-и-запуск)
- [Лабораторные работы](#лабораторные-работы)
- [Структура проекта](#структура-проекта)
- [Разработчики](#разработчики)

## 🎯 О проекте

**ExpressDelivery** - это веб-приложение для управления процессом доставки товаров. Система позволяет клиентам создавать заказы, указывать данные для доставки и отслеживать статус заказов.

### Основные возможности:
- 📦 Создание заказов доставки
- 👤 Управление клиентской информацией
- 📋 Просмотр истории заказов
- 📤 Экспорт данных в различные форматы
- 🎨 Современный адаптивный интерфейс

## ⚙️ Функциональность

### Для клиентов:
- Регистрация заказов доставки
- Указание персональных данных и адреса
- Выбор срочности доставки
- Просмотр статуса заказов

### Для администраторов:
- Просмотр всех заказов
- Управление статусами доставки
- Экспорт данных в JSON, CSV, YAML
- Статистика и аналитика

## 🏗️ Архитектура

Проект реализован с использованием **многослойной архитектуры**:

### Слои системы:
1. **Presentation Layer** (Слой представления)
   - HTML/CSS/JavaScript
   - Flask Templates
   - Адаптивный дизайн

2. **Business Logic Layer** (Слой бизнес-логики)
   - Python Flask
   - Обработка заказов
   - Валидация данных

3. **Data Access Layer** (Слой доступа к данным)
   - PostgreSQL
   - SQL-запросы
   - Модели данных

4. **Database Layer** (Слой базы данных)
   - Таблицы и связи
   - Миграции
   - Резервное копирование

5. ## 🗃️ База данных

### ER-диаграмма

```   \mermaid
erDiagram
    CUSTOMERS {
        int id PK "SERIAL"
        string name "VARCHAR(100)"
        string phone "VARCHAR(20)"
        string email "VARCHAR(100)"
        text address "TEXT"
        timestamp created_at "TIMESTAMP"
    }
    
    PRODUCTS {
        int id PK "SERIAL"
        string name "VARCHAR(200)"
        text description "TEXT"
        decimal price "DECIMAL(10,2)"
        int stock_quantity "INTEGER"
        string category "VARCHAR(100)"
        timestamp created_at "TIMESTAMP"
    }
    
    ORDERS {
        int id PK "SERIAL"
        int customer_id FK "INTEGER"
        timestamp order_date "TIMESTAMP"
        string status "VARCHAR(50)"
        decimal total_amount "DECIMAL(10,2)"
        text delivery_address "TEXT"
        timestamp created_at "TIMESTAMP"
    }
    
    ORDER_ITEMS {
        int id PK "SERIAL"
        int order_id FK "INTEGER"
        int product_id FK "INTEGER"
        int quantity "INTEGER"
        decimal unit_price "DECIMAL(10,2)"
        decimal subtotal "DECIMAL(10,2)"
    }
    
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "includes"

## 🚀 Установка и запуск

### Предварительные требования:
- Docker
- Docker Compose

### Быстрый запуск:

```bash
# Клонирование репозитория
git clone https://github.com/your-username/express-delivery.git
cd express-delivery

# Запуск приложения
docker-compose up --build# delivery_project
