# Zendesk Incremental Export Tool

Herramienta para realizar exportaciones incrementales de tickets de Zendesk usando la API de Incremental Exports con paginación basada en cursor.

## Características

- **Exportación Incremental**: Usa cursor-based pagination para exportar solo los tickets nuevos/modificados
- **Persistencia de Estado**: Guarda el cursor entre ejecuciones para continuar desde donde quedaste
- **Exportación de Comentarios**: Incluye comentarios de tickets en la exportación
- **Exportación de Eventos**: Soporta exportación de eventos de tickets con comentarios
- **Campos Configurables**: Selecciona qué campos exportar modificando la configuración
- **Rate Limiting**: Manejo automático de límites de la API

## Instalación

```bash
cd ZDK_IncrementalExports_ExmapleTool

# Crear entorno virtual (recomendado)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# o: venv\Scripts\activate  # Windows

# Instalar dependencias
pip install -r requirements.txt
```

## Configuración

1. Copia el archivo de ejemplo de configuración:
   ```bash
   cp .env.example .env
   ```

2. Edita `.env` con tus credenciales de Zendesk:
   ```
   ZENDESK_SUBDOMAIN=tu_subdominio
   ZENDESK_EMAIL=tu_email@empresa.com
   ZENDESK_API_TOKEN=tu_api_token
   ```

## Uso

### Exportación Inicial de Tickets

Para la primera exportación, especifica una fecha de inicio:

```bash
# Desde una fecha específica
python main.py tickets --start-time 2024-01-01

# Últimos N días
python main.py tickets --days-ago 30

# Sin comentarios (más rápido)
python main.py tickets --start-time 2024-01-01 --no-comments
```

### Exportaciones Incrementales

Después de la primera exportación, usa `--continue` para exportar solo cambios nuevos:

```bash
python main.py tickets --continue
```

### Exportación de Eventos

```bash
# Exportar eventos de tickets
python main.py events --start-time 2024-01-01

# Continuar desde última exportación
python main.py events --continue
```

### Comandos Adicionales

```bash
# Ver estado actual de exportaciones
python main.py status

# Listar campos disponibles
python main.py fields

# Resetear estado (para empezar de nuevo)
python main.py reset --confirm
python main.py reset --type tickets --confirm  # Solo tickets
```

## Estructura de Archivos Generados

```
exports/
├── tickets_20240115_143022.csv      # Exportación de tickets
├── ticket_events_20240115_150033.csv # Exportación de eventos
└── comments_20240115_151044.csv     # Comentarios (si se exportan por separado)

export_state.json                     # Estado guardado (cursores)
```

## Configuración de Campos

Para seleccionar qué campos exportar, edita `config.py`:

```python
class TicketFields:
    FIELD_CONFIG = {
        "id": True,           # Incluir
        "subject": True,      # Incluir
        "description": False, # Excluir
        # ...
    }
```

## Programar Exportaciones

### Linux/Mac (cron)

```bash
# Editar crontab
crontab -e

# Exportar cada lunes a las 2 AM
0 2 * * 1 cd /ruta/a/ZDK_IncrementalExports_ExmapleTool && /ruta/a/venv/bin/python main.py tickets --continue >> /var/log/zendesk_export.log 2>&1
```

### Windows (Task Scheduler)

1. Abre Task Scheduler
2. Crea una nueva tarea básica
3. Configura el trigger (semanal, mensual, etc.)
4. Acción: Ejecutar programa
5. Programa: `python`
6. Argumentos: `main.py tickets --continue`
7. Iniciar en: `C:\ruta\a\ZDK_IncrementalExports_ExmapleTool`

## API Rate Limits

La API de Zendesk Incremental Exports tiene un límite de 10 requests por minuto. El script maneja esto automáticamente esperando cuando es necesario.

## Troubleshooting

### Error: "Missing Zendesk credentials"
Verifica que el archivo `.env` existe y tiene las credenciales correctas.

### Error: "No saved cursor found"
Para la primera ejecución debes usar `--start-time` o `--days-ago`.

### Exportación muy lenta
Usa `--no-comments` para omitir la descarga de comentarios, que requiere una llamada API adicional por ticket.

## Licencia

MIT
