# DBHub читає DSN зі змінної середовища; задайте DBHUB_DSN зі сховища секретів.
DSN="${DBHUB_DSN:?Задайте DSN користувача лише для читання}" npx -y @bytebase/dbhub@2.2.0 --transport stdio
