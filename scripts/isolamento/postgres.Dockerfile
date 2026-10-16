FROM postgres:17
# Certificado exclusivo deste banco descartável; nenhuma chave real é usada.
RUN openssl req -new -x509 -nodes -days 30 -subj /CN=banco \
    -keyout /tmp/server.key -out /tmp/server.crt \
    && chown postgres:postgres /tmp/server.key /tmp/server.crt \
    && chmod 600 /tmp/server.key
