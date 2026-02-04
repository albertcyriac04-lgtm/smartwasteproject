import sys

try:
    import pymysql
except Exception as exc:
    print(f"ERROR: PyMySQL not installed or import failed: {exc}")
    sys.exit(1)


def main() -> int:
    host = "127.0.0.1"
    user = "root"
    password = "1234"
    db_name = "smartwasteproject_db"

    try:
        connection = pymysql.connect(host=host, user=user, password=password)
    except Exception as exc:
        print(f"ERROR: Unable to connect to MySQL as {user}@{host}: {exc}")
        return 2

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        connection.commit()
    except Exception as exc:
        print(f"ERROR: Failed to create database {db_name}: {exc}")
        return 3
    finally:
        try:
            connection.close()
        except Exception:
            pass

    print("DB_CREATED_OR_EXISTS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



