# Rompecabezas 15 — Python e IDA*

Juego interactivo 4×4 con interfaz HTML, CSS y JavaScript estáticos, servido por
una API local en Python. El tablero inicial y los colores de las fichas siguen
la imagen `img/puzzle.png`; las fichas rojas son 1, 3, 6, 8, 9, 11 y 14, y las
restantes son color marfil.

## Ejecutar

Requiere Python 3.10 o posterior.

```powershell
python -m puzzle.server
```

Abre <http://127.0.0.1:8000>. Cada inicio, reinicio o cambio de destino genera
una disposición aleatoria alcanzable en hasta 28 movimientos desde la
configuración elegida. Puedes mover las fichas adyacentes haciendo clic,
elegir en el panel derecho el destino Horizontal, Vertical, Diagonal, Caracol,
Espiral o Imposible, configurar el máximo de pasos (100 por defecto), pedir una
solución y reproducir la ruta óptima con una pausa de 0.5 segundos entre
movimientos. La vista dividida muestra el tablero fijo y hasta 120 estados del
grafo de búsqueda, más la ruta hallada; el grafo crece hacia abajo y se recorre
con scroll vertical, mientras que los ramales anchos permiten scroll horizontal.
El límite admite valores de 0 a 100 pasos. El resultado y las métricas indican
el destino seleccionado. Al elegir Imposible, el tablero conserva la paridad de
una mezcla Horizontal, opuesta a la del destino. El solver detecta esa diferencia
antes de explorar estados y termina de inmediato con «Sin solución» y 0 estados
expandidos. No es un bloqueo: Reproducir queda deshabilitado porque no hay una
ruta, pero puedes elegir otro destino o reiniciar el tablero. Los controles `−`
y `+` ajustan el tamaño de sus miniaturas en incrementos de 0.1× desde 1.0×
(100%) e indican el factor y el porcentaje.

## Desplegar en FastAPI Cloud

El punto de entrada ASGI está en `main.py` y exporta `app` (`main:app`).
`requirements.txt` declara `fastapi[standard]`, que incluye el comando `fastapi`
usado por la plataforma y Uvicorn. Si el despliegue pide una ruta explícita,
indica `main.py` o `main:app`, según el campo de configuración.
Para comprobar localmente el mismo punto de entrada ASGI:

```powershell
uvicorn main:app --host 127.0.0.1 --port 8000
```

## Algoritmo

Para el tablero 4×4, el solver usa IDA*: búsqueda iterativa en profundidad
limitada por el costo `g + h`. La heurística suma la distancia Manhattan y los
conflictos lineales de pares de fichas disjuntos; por tanto mantiene una cota
admisible y encuentra una ruta óptima. IDA* reduce el uso de memoria frente a A*,
algo importante para el espacio de estados del rompecabezas 15. También evita
estados repetidos en cada iteración y comprueba la paridad del tablero antes de
buscar una solución imposible.

El tablero de la imagen se resuelve en 49 movimientos con el límite por defecto.

## Pruebas

Las pruebas unitarias usan `unittest`. Las pruebas de navegador requieren
Playwright y Chromium:

```powershell
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
```

`tests/test_solver.py` cubre la solución óptima, la paridad, la heurística y el
límite configurable. `tests/test_browser.py` verifica el tablero 4×4, los colores,
el movimiento manual, la búsqueda y el primer paso de la reproducción temporizada.
