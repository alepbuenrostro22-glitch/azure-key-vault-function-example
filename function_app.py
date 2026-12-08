import json
import os
import azure.functions as func
import psycopg2
from psycopg2.extras import RealDictCursor

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)

def get_connection():
    return psycopg2.connect(
        host=os.environ["PG_HOST"],
        database=os.environ["PG_DATABASE"],
        user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
        port=5432,
        sslmode="require"
    )

@app.route(route="salud", methods=["GET"])
def salud(req: func.HttpRequest) -> func.HttpResponse:
    host_resuelto = os.environ.get("PG_HOST", "NO_RESUELTO")
    db_resuelta = os.environ.get("PG_DATABASE", "NO_RESUELTO")
    tiene_password = bool(os.environ.get("PG_PASSWORD"))

    payload = {
        "estado": "OK",
        "mensaje": "Secretos inyectados desde Azure Key Vault via Managed Identity",
        "pg_host": host_resuelto,
        "pg_database": db_resuelta,
        "password_cargado": tiene_password
    }
    return func.HttpResponse(
        json.dumps(payload, ensure_ascii=False),
        status_code=200,
        mimetype="application/json"
    )

@app.route(route="notas", methods=["GET", "POST"])
def notas(req: func.HttpRequest) -> func.HttpResponse:
    try:
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)

        # Crea la tabla automáticamente si aún no existe
        cur.execute("""
            CREATE TABLE IF NOT EXISTS notas (
                id SERIAL PRIMARY KEY,
                autor VARCHAR(100) NOT NULL,
                contenido TEXT NOT NULL,
                creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

        if req.method == "GET":
            cur.execute("SELECT id, autor, contenido, creado_en::text FROM notas ORDER BY id DESC;")
            filas = cur.fetchall()
            cur.close()
            conn.close()
            return func.HttpResponse(
                json.dumps(filas, ensure_ascii=False),
                status_code=200,
                mimetype="application/json"
            )

        if req.method == "POST":
            body = req.get_json()
            autor = body.get("autor", "").strip()
            contenido = body.get("contenido", "").strip()

            if not autor or not contenido:
                cur.close()
                conn.close()
                return func.HttpResponse(
                    json.dumps({"error": "Los campos 'autor' y 'contenido' son obligatorios"}),
                    status_code=400,
                    mimetype="application/json"
                )

            cur.execute(
                "INSERT INTO notas (autor, contenido) VALUES (%s, %s) RETURNING id, autor, contenido, creado_en::text;",
                (autor, contenido)
            )
            nueva_nota = cur.fetchone()
            conn.commit()
            cur.close()
            conn.close()
            return func.HttpResponse(
                json.dumps(nueva_nota, ensure_ascii=False),
                status_code=201,
                mimetype="application/json"
            )

    except Exception as e:
        return func.HttpResponse(
            json.dumps({"error": str(e)}, ensure_ascii=False),
            status_code=500,
            mimetype="application/json"
        )
