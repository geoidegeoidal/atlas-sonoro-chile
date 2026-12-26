<h1 align="center">Chincol</h1>

<p align="center">
  <b>A sound atlas of the birds of Chile: 110 birds, each one drawn by its own song.</b><br>
  While the recording plays, the song grows into a form of points and lines in three dimensions.<br>
  It is named after the chincol, a native sparrow that lives across most of Chile and whose song changes from place to place.
</p>

<p align="center">
  <a href="https://julloa.space/atlas-sonoro-chile/"><b>Open the atlas</b></a>
  &nbsp;·&nbsp;
  <a href="README.md">Español</a>
</p>

<p align="center">
  <a href="https://julloa.space/atlas-sonoro-chile/"><img src="media/canto.gif" width="800" alt="The song of the austral thrush is drawn note by note while it plays"></a>
</p>

> **Based on the work of Lucio Arese.** In his film [Visualizing Bird Songs](https://www.youtube.com/watch?v=7lEiYqCV25s), Arese draws a bird's song as a form of points and lines in space. The idea is his. This atlas applies it to the birds of Chile.

## How to read a form

| In the form | Means |
| --- | --- |
| **Height** | Pitch: higher up, higher note |
| **Distance from the centre** | Loudness: farther out, louder |
| **Angle** | Time: the song turns once around the axis from beginning to end |
| **Colour** | Pitch, on the same scale for every bird: blue for deep, red and orange for the middle, white for the highest |
| **Numbers** | Beside every point, its amplitude (0 to 1) and its pitch in kHz |

The song is measured 60 times a second. Each measurement is a point: new ones arrive large and white, then shrink and take their colour.

## What the atlas holds

<table>
  <tr>
    <td width="50%"><img src="media/portada.jpg" alt="The song of the long-tailed meadowlark being drawn: points with their numbers, the bird's caption below and Chile at the edge"></td>
    <td width="50%"><img src="media/ave.jpg" alt="The chucao tapaculo, with its whole photograph, its text and its facts"></td>
  </tr>
  <tr>
    <td colspan="2"><img src="media/lista.jpg" alt="The index of all 110 birds, by zone"></td>
  </tr>
</table>

| | |
| --- | --- |
| **One song at a time** | The form fills the screen and grows while it plays. When it ends the next song follows, north to south |
| **Chile is the navigation** | The country, at the edge, works as a scroll bar: every dot is a bird, and the coast lights up where that bird is reported |
| **Every point with its numbers** | Amplitude and pitch beside each measurement, live readings and a colour scale that marks each bird's range of voice |
| **A caption for each bird** | Whole photograph, short text, range, sightings, conservation status, family and the months when it is seen |
| **Index with search** | All 110 birds by zone; search in Spanish, English or Latin |
| **For everyone** | In Spanish and English, on computers, tablets and phones, also with the keyboard alone |

## Try it on your computer

You need Python 3 and an internet connection: photographs load from iNaturalist. The songs travel with the site.

```sh
python atlas/serve.py
```

Open <http://localhost:8766>. On Windows you can also double-click `atlas/start.cmd`.

## How it is made

The site is plain JavaScript and WebGL 2, with no libraries. It does not analyse sound in your browser: the songs arrive already measured, and each plays from its own excerpt, cleaned and levelled.

```mermaid
flowchart LR
  A["Recordings<br>on iNaturalist"] --> B["tools/song.py<br>pitch and loudness,<br>60 times a second"]
  D["Facts about each bird<br>tools/facts.py"] --> C
  B --> C["tools/build.py"]
  C --> E["birds.js"]
  E --> F["The site<br>WebGL 2"]
  A --> G["tools/clean.py<br>no wind, less background,<br>one loudness"]
  E --> G
  G --> H["audio/<br>110 excerpts"]
  H --> F
```

### What is done to each recording

A page can neither filter nor raise a sound that another site serves. So the atlas keeps, from each recording, only the stretch it draws, with three changes:

| Change | How |
| --- | --- |
| **Out with what is not the bird** | What lies below its voice is removed: wind, traffic, a hand on the microphone. The cut sits well under its low notes, never above 1.2 kHz |
| **Less background** | Steady background goes down 12 dB. It is not removed, and it goes down less where that would thin the song |
| **One loudness** | All songs end at an even loudness to the ear (less than 2 dB apart), measured inside the bird's voice and only while it sings. The bird's own strong notes are not turned down. A knock cannot stand far above the song |

Nothing is cut out or moved in time: the form was measured on the original recording and still fits.

| Folder | Holds |
| --- | --- |
| `atlas` | The site |
| `atlas/audio` | The 110 song excerpts, cleaned and levelled. They are generated: do not edit them by hand |
| `atlas/tools` | Finds recordings and facts, measures the songs, cleans the audio and builds the published folder |
| `atlas/test` | Tests |
| `docs` | The published site. It is generated: do not edit it by hand |
| `media` | The pictures in this document |

<details>
<summary><b>Change it and publish it</b></summary>

GitHub Pages serves the `docs` folder. Change the files in `atlas`, then rebuild it with the public address:

```sh
python atlas/tools/release.py https://julloa.space/atlas-sonoro-chile/ --to docs
```

If you change the recordings or their measurements, make the excerpts again first:

```sh
python atlas/tools/clean.py
```

Run the tests with:

```sh
node --test atlas/test/shape.test.js
python -m unittest discover -s atlas/test
```

The Python tests and the measuring tools need NumPy. The measuring tools also need ffmpeg.

</details>

## Sources and licences

| What | Where it comes from |
| --- | --- |
| **The idea** | [Visualizing Bird Songs](https://www.youtube.com/watch?v=7lEiYqCV25s) by Lucio Arese |
| **Recordings and photographs** | Their authors, who shared them on [iNaturalist](https://www.inaturalist.org/) under Creative Commons licences. **Most allow non-commercial use only.** The site names every author, licence and source. The songs play from trimmed and changed copies (filtered and levelled, as explained above), each under the licence of its recording |
| **Months, range and status** | iNaturalist. They show where and when people report each bird: they are not a census |
| **Texts** | Written for the atlas, with the help of Wikipedia |
| **Map** | [Natural Earth](https://www.naturalearthdata.com/) |

This repository keeps the measurements, the credits, the links and the 110 changed audio clips, each under the licence of its original recording. From each recording it keeps only the stretch it draws; in about half of them, which are short recordings, that stretch is nearly the whole recording. It does not keep the photographs. The screenshots in this document show three photographs: the austral thrush by vetfred (CC BY-NC), the long-tailed meadowlark by Nestor Galina (CC BY) and the chucao tapaculo by pedro vargas (CC BY-NC).

## Author

Created by **Jorge Ulloa Roa**, geographer.
[GitHub](https://github.com/geoidegeoidal) · [LinkedIn](https://www.linkedin.com/in/jorge-ulloa-roa/) · [julloa.space](https://julloa.space/)
