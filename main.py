from __future__ import annotations  # Включаем отложенные аннотации

from datetime import datetime  # Тип даты и времени
import os  # Чтение переменных окружения

import psycopg2  # Клиент PostgreSQL
from fastapi import FastAPI, HTTPException  # FastAPI и HTTP-исключения
from pydantic import BaseModel, Field  # Валидация и описание схем
from psycopg2.extras import RealDictCursor  # Курсор, возвращающий dict
from starlette_prometheus import PrometheusMiddleware, Prometheus

app = FastAPI()  # Инициализация приложения FastAPI

DB_DSN = os.getenv(
    "DB_DSN"
)  


class Task(BaseModel):  # Полная модель задачи
    task_id: int = Field(..., description="Unique task identifier")  # ID задачи
    description: str = Field(..., description="Task description")  # Описание
    time: datetime = Field(..., description="When the task is scheduled")  # Время
    worker: str = Field(..., description="Person doing the task")  # Исполнитель
    lead: str = Field(..., description="Lead assigning the task")  # Руководитель


class TaskCreate(BaseModel):  # Тело запроса для создания
    description: str  # Описание
    time: datetime  # Время
    worker: str  # Исполнитель
    lead: str  # Руководитель


class TaskUpdate(BaseModel):  # Тело запроса для обновления
    description: str | None = None  # Новое описание
    time: datetime | None = None  # Новое время
    worker: str | None = None  # Новый исполнитель
    lead: str | None = None  # Новый руководитель


def get_conn():  # Получаем соединение с БД
    return psycopg2.connect(DB_DSN, cursor_factory=RealDictCursor)  # Простое подключение без пулов

@app.get("/")
def home_page():
    return {"message": "Fastapi pet-project!"}

@app.get("/tasks", response_model=list[Task])  # Список всех задач
def list_tasks() -> list[Task]:  # Хендлер GET /tasks
    with get_conn() as conn:  # Открываем соединение
        with conn.cursor() as cur:  # Берем курсор
            cur.execute("SELECT task_id, description, time, worker, lead FROM tasks ORDER BY task_id")  # Читаем задачи
            rows = cur.fetchall()  # Получаем все строки
            return [Task(**row) for row in rows]  # Преобразуем в модели


@app.get("/tasks/{task_id}", response_model=Task)  # Получение одной задачи
def get_task(task_id: int) -> Task:  # Хендлер GET /tasks/{task_id}
    with get_conn() as conn:  # Открываем соединение
        with conn.cursor() as cur:  # Берем курсор
            cur.execute(
                "SELECT task_id, description, time, worker, lead FROM tasks WHERE task_id = %s",
                (task_id,),
            )  # Читаем задачу по ID
            row = cur.fetchone()  # Берем одну строку
            if not row:  # Если нет результата
                raise HTTPException(status_code=404, detail="Task not found")  # Отдаем 404
            return Task(**row)  # Возвращаем модель


@app.post("/tasks", response_model=Task, status_code=201)  # Создание задачи
def create_task(task_in: TaskCreate) -> Task:  # Хендлер POST /tasks
    with get_conn() as conn:  # Открываем соединение
        with conn.cursor() as cur:  # Берем курсор
            cur.execute(
                """
                INSERT INTO tasks (description, time, worker, lead)
                VALUES (%s, %s, %s, %s)
                RETURNING task_id, description, time, worker, lead
                """,
                (task_in.description, task_in.time, task_in.worker, task_in.lead),
            )  # Вставляем и возвращаем строку
            row = cur.fetchone()  # Берем вставленную строку
            conn.commit()  # Фиксируем изменения
            return Task(**row)  # Возвращаем модель


@app.put("/tasks/{task_id}", response_model=Task)  # Обновление задачи
def update_task(task_id: int, task_update: TaskUpdate) -> Task:  # Хендлер PUT /tasks/{task_id}
    data = task_update.dict(exclude_none=True)  # Достаем переданные поля
    if not data:  # Если нет данных
        raise HTTPException(status_code=400, detail="No data provided")  # 400, так как нечего обновлять
    set_clause = ", ".join(f"{key} = %s" for key in data.keys())  # Формируем SET
    values = list(data.values()) + [task_id]  # Значения для запроса
    with get_conn() as conn:  # Открываем соединение
        with conn.cursor() as cur:  # Берем курсор
            cur.execute(
                f"UPDATE tasks SET {set_clause} WHERE task_id = %s RETURNING task_id, description, time, worker, lead",
                values,
            )  # Обновляем задачу
            row = cur.fetchone()  # Читаем результат
            if not row:  # Если не нашли
                conn.rollback()  # Откатываем
                raise HTTPException(status_code=404, detail="Task not found")  # 404
            conn.commit()  # Фиксируем
            return Task(**row)  # Возвращаем модель


@app.delete("/tasks/{task_id}", status_code=204)  # Удаление задачи
def delete_task(task_id: int) -> None:  # Хендлер DELETE /tasks/{task_id}
    with get_conn() as conn:  # Открываем соединение
        with conn.cursor() as cur:  # Берем курсор
            cur.execute("DELETE FROM tasks WHERE task_id = %s RETURNING task_id", (task_id,))  # Удаляем задачу
            row = cur.fetchone()  # Смотрим, удалилось ли
            if not row:  # Если нет
                conn.rollback()  # Откат
                raise HTTPException(status_code=404, detail="Task not found")  # 404
            conn.commit()  # Фиксируем
            return None  # Ничего не возвращаем
