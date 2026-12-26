<h1 align="center">Chincol</h1>

<p align="center">
  <b>Atlas sonoro de las aves de Chile: 110 aves, cada una dibujada por su propio canto.</b><br>
  Mientras suena la grabación, el canto crece como una figura de puntos y líneas en tres dimensiones.<br>
  Lleva el nombre del chincol, un ave nativa que vive en casi todo Chile y cuyo canto cambia de una zona a otra.
</p>

<p align="center">
  <a href="https://julloa.space/atlas-sonoro-chile/"><b>Abrir el atlas</b></a>
  &nbsp;·&nbsp;
  <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="https://julloa.space/atlas-sonoro-chile/"><img src="media/canto.gif" width="800" alt="El canto del zorzal se dibuja nota a nota mientras suena"></a>
</p>

> **Basado en el trabajo de Lucio Arese.** En su película [Visualizing Bird Songs](https://www.youtube.com/watch?v=7lEiYqCV25s), Arese dibuja el canto de un ave como una figura de puntos y líneas en el espacio. La idea es suya. Este atlas la aplica a las aves de Chile.

## Cómo leer una figura

| En la figura | Significa |
| --- | --- |
| **Altura** | Tono: más arriba, más agudo |
| **Distancia al centro** | Intensidad: más lejos, más fuerte |
| **Ángulo** | Tiempo: el canto da una vuelta completa de principio a fin |
| **Color** | Tono, con la misma escala para todas las aves: azul lo grave, rojo y naranja lo medio, blanco lo más agudo |
| **Números** | Junto a cada punto, su amplitud (de 0 a 1) y su tono en kHz |

El canto se mide 60 veces por segundo. Cada medición es un punto: los nuevos llegan grandes y blancos, y luego se achican y toman su color.

## Qué hay en el atlas

<table>
  <tr>
    <td width="50%"><img src="media/portada.jpg" alt="El canto de la loica dibujándose: puntos con sus números, la ficha del ave abajo y Chile al borde"></td>
    <td width="50%"><img src="media/ave.jpg" alt="El chucao, con su foto completa, su texto y sus datos"></td>
  </tr>
  <tr>
    <td colspan="2"><img src="media/lista.jpg" alt="El índice de las 110 aves, por zona"></td>
  </tr>
</table>

| | |
| --- | --- |
| **Un canto a la vez** | La figura llena la pantalla y crece mientras suena. Al terminar sigue el canto siguiente, de norte a sur |
| **Chile es la navegación** | El país, al borde, hace de barra de desplazamiento: cada punto es un ave, y la costa se enciende donde esa ave se registra |
| **Cada punto con sus números** | Amplitud y tono junto a cada medición, lecturas en vivo y una escala de color que marca el rango de voz de cada ave |
| **La ficha de cada ave** | Foto completa, texto breve, distribución, registros, estado de conservación, familia y meses en que se ve |
| **Índice con buscador** | Las 110 aves por zona; se buscan en español, inglés o latín |
| **Para cualquiera** | En español e inglés, en computador, tableta y teléfono, también solo con teclado |

## Probarlo en tu computador

Necesitas Python 3 y conexión a internet: las fotos se cargan desde iNaturalist. Los cantos viajan con el sitio.

```sh
python atlas/serve.py
```

Abre <http://localhost:8766>. En Windows también puedes hacer doble clic en `atlas/start.cmd`.

## Cómo está hecho

El sitio es JavaScript y WebGL 2, sin bibliotecas. No analiza sonido en tu navegador: los cantos ya vienen medidos, y cada uno suena desde un extracto propio, limpio y nivelado.

```mermaid
flowchart LR
  A["Grabaciones<br>en iNaturalist"] --> B["tools/song.py<br>tono e intensidad,<br>60 veces por segundo"]
  D["Datos de cada ave<br>tools/facts.py"] --> C
  B --> C["tools/build.py"]
  C --> E["birds.js"]
  E --> F["El sitio<br>WebGL 2"]
  A --> G["tools/clean.py<br>sin viento, menos fondo,<br>un mismo volumen"]
  E --> G
  G --> H["audio/<br>110 extractos"]
  H --> F
```

### Qué se le hace a cada grabación

Una página no puede filtrar ni subir el volumen de un sonido que sirve otro sitio. Por eso el atlas guarda, de cada grabación, solo el tramo que dibuja, con tres cambios:

| Cambio | Cómo |
| --- | --- |
| **Fuera lo que no es el ave** | Se quita lo que queda bajo su voz: viento, tráfico, roces del micrófono. El corte va bien por debajo de sus notas graves, nunca sobre 1,2 kHz |
| **Menos ruido de fondo** | El fondo constante baja 12 dB. No se elimina, y baja menos si eso adelgaza el canto |
| **Un mismo volumen** | Todos los cantos quedan a un volumen parejo al oído (menos de 2 dB entre uno y otro), medido dentro de la voz del ave y solo mientras canta. Las notas fuertes del ave no se recortan. Un golpe no puede quedar muy por encima del canto |

Nada se corta ni se mueve en el tiempo: la figura se midió sobre la grabación original y sigue calzando.

| Carpeta | Contiene |
| --- | --- |
| `atlas` | El sitio |
| `atlas/audio` | Los 110 extractos de canto, limpios y nivelados. Se generan: no los edites a mano |
| `atlas/tools` | Busca grabaciones y datos, mide los cantos, limpia los audios y arma la carpeta publicada |
| `atlas/test` | Pruebas |
| `docs` | El sitio publicado. Se genera: no lo edites a mano |
| `media` | Las imágenes de este documento |

<details>
<summary><b>Cambiarlo y publicarlo</b></summary>

GitHub Pages sirve la carpeta `docs`. Cambia los archivos de `atlas` y vuelve a generarla con la dirección pública:

```sh
python atlas/tools/release.py https://julloa.space/atlas-sonoro-chile/ --to docs
```

Si cambias las grabaciones o sus mediciones, vuelve a generar los extractos antes:

```sh
python atlas/tools/clean.py
```

Corre las pruebas con:

```sh
node --test atlas/test/shape.test.js
python -m unittest discover -s atlas/test
```

Las pruebas de Python y las herramientas de medición necesitan NumPy. Las herramientas de medición también necesitan ffmpeg.

</details>

## Fuentes y licencias

| Qué | De dónde viene |
| --- | --- |
| **La idea** | [Visualizing Bird Songs](https://www.youtube.com/watch?v=7lEiYqCV25s), de Lucio Arese |
| **Grabaciones y fotos** | De sus autores, que las compartieron en [iNaturalist](https://www.inaturalist.org/) con licencias Creative Commons. **La mayoría permite solo uso no comercial.** El sitio nombra a cada autor, su licencia y su fuente. Los cantos suenan desde copias recortadas y modificadas (filtradas y niveladas, como se explica arriba), cada una con la licencia de su grabación |
| **Meses, distribución y estado** | iNaturalist. Muestran dónde y cuándo la gente reporta cada ave: no son un censo |
| **Textos** | Escritos para el atlas, con apoyo de Wikipedia |
| **Mapa** | [Natural Earth](https://www.naturalearthdata.com/) |

Este repositorio guarda las mediciones, los créditos, los enlaces y los 110 audios ya modificados, cada uno bajo la licencia de su grabación original. De cada grabación guarda solo el tramo que dibuja; en cerca de la mitad, que son grabaciones cortas, ese tramo es la grabación casi entera. No guarda las fotos. Las capturas de este documento muestran tres fotos: el zorzal, de vetfred (CC BY-NC); la loica, de Nestor Galina (CC BY); y el chucao, de pedro vargas (CC BY-NC).

## Autor

Creado por **Jorge Ulloa Roa**, geógrafo.
[GitHub](https://github.com/geoidegeoidal) · [LinkedIn](https://www.linkedin.com/in/jorge-ulloa-roa/) · [julloa.space](https://julloa.space/)
