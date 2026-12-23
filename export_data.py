# Export from the restored cluster
def export_forma(db):
    queries = {
        "firms":    "SELECT * FROM firms    WHERE id = 1",
        "projects": "SELECT * FROM projects WHERE firm = 1",
        "tasks":    "SELECT * FROM tasks    WHERE firm = 1",
        "notes":    "SELECT * FROM notes    WHERE firm = 1",
    }

    for name, query in queries.items():
        path = f"/drill/{name}.csv"
        db.sql(f"\\copy ({query}) to '{path}' with (format csv)", past=True)
