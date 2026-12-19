import psycopg

from .config import DATABASE_URL


def connect() -> psycopg.Connection:
    return psycopg.connect(DATABASE_URL)


def to_vector_literal(vec: list[float]) -> str:
    """pgvector accepts '[0.1,0.2,...]' text cast to ::vector."""
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
