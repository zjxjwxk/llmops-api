docker run \
--name postgres \
--restart=unless-stopped \
-e POSTGRES_USER=postgres \
-e POSTGRES_PASSWORD=19981018 \
-v postgres:/var/lib/postgresql \
-p 5432:5432 \
-d postgres