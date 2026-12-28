
Pasos:
1. Conectarme a la maquina virtual
2. Activar FortiClient
3. Conectarme desde Remmina a TowerUPC

Additional details:
Solamente tiene que estar encendida la maquina, y cuando al pasar un tiempo saca la pantalla de proteccion no pasa nada, el RDP sigue funcionando.

## Que pasa con las simulaciones si me desconecto
Docker y las simulaciones corren en el PC remoto. Mi portatil, la VM y el RDP son solo la "pantalla" para verlo.

Siguen funcionando (simulacion y docker compose) si:
- Cierro la conexion RDP (con la X o Disconnect)
- Cierro o apago la VM (tambien se corta FortiClient, no pasa nada)
- Apago mi portatil
- Se bloquea la pantalla del PC remoto

Solo se paran si, en el PC remoto:
- Cierro la sesion de Windows (Sign out)
- Se apaga o se reinicia (ojo con Windows Update)
- Se suspende o hiberna: se quedan en pausa y no me puedo conectar hasta que se despierte. Poner la suspension en "Never" (Settings > System > Power)

Para volver a verlo: encender la VM, activar FortiClient y conectarme por RDP con el mismo usuario (miguel.angel.donado).

## Setup en el PC remoto (Windows)
1. `wsl --install` en PowerShell y reiniciar
2. Instalar Docker Desktop y activar Ubuntu en Settings > Resources > WSL integration
3. Abrir la terminal de Ubuntu (no PowerShell). El proyecto esta en `~/thesis`

## Lanzar simulaciones
Docker Desktop tiene que estar abierto. En la terminal de Ubuntu:

```sh
cd ~/thesis
docker compose up -d

# Lanzar en segundo plano (sigue aunque cierre la terminal de Ubuntu)
docker compose exec -d app sh -c "python -u scripts/run_batch.py <study> > run.log 2>&1"

# Ver el progreso (Ctrl+C deja de mirar, no para la simulacion)
tail -f run.log
```

Si se ha cerrado la sesion o reiniciado el PC: abrir Docker Desktop, `docker compose up -d` y volver a lanzar la simulacion.