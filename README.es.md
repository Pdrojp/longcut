# longcut

**Convierte videos largos de una persona hablando en clips cortos de resumen, con subtítulos, editados con Claude Code.**

[English](README.md)

Grabas 10, 20 o 40 minutos de alguien hablando y necesitas un reel de 60 segundos con un
buen gancho, sin silencios y con subtítulos. `longcut` divide ese trabajo en dos:

- **La decisión editorial** (qué frases quedan y en qué orden) la toma un agente de IA
  (Claude Code) leyendo una transcripción numerada con tiempos. O tú, a mano.
- **El trabajo de video** (transcripción, cortes exactos, formato vertical, subtítulos
  palabra por palabra y normalización de volumen) lo hace una herramienta de línea de
  comandos sobre ffmpeg.

El resultado solo contiene cosas que la persona dijo de verdad. No se genera nada.

## Instalación

Necesitas Python 3.9 o superior y [ffmpeg](https://ffmpeg.org/download.html)
(`brew install ffmpeg` en Mac, `winget install ffmpeg` en Windows).

```bash
pip install "git+https://github.com/Pdrojp/longcut.git#egg=longcut[local]"
```

## Uso rápido

```bash
# 1. Transcribir (crea la carpeta charla.longcut/ junto al video)
longcut transcribe charla.mp4 --lang es

# 2a. Solo quitar silencios y muletillas (eh, em, mmm…)
longcut tighten charla.mp4
longcut render charla.mp4 --cuts charla.longcut/cuts.tight.json --format 16x9

# 2b. O armar un resumen (a mano o con Claude Code)
longcut check  charla.mp4 --cuts charla.longcut/cuts.json   # duración y texto exacto
longcut render charla.mp4 --cuts charla.longcut/cuts.json --format 9x16
```

Los videos quedan en `charla.longcut/out/`, cada uno con su `.srt` y un `.ranges.txt` con
los tiempos del original, para terminarlo en Premiere, DaVinci o CapCut.

## Con Claude Code

```bash
longcut install-skill --user
```

Y luego le pides, por ejemplo:

> Hazme un resumen vertical de 60 segundos de `entrevista.mp4` con subtítulos, y un clip de
> 30 segundos sobre la pregunta de precios.

Claude transcribe, lee la transcripción, elige y ordena los fragmentos (gancho → contexto →
ideas clave → cierre), revisa el texto y la duración con `longcut check`, renderiza y te
dice qué gancho escogió.

## Privacidad

- `--engine local` deja el audio y la transcripción en tu computadora.
- `--engine groq` sube una pista de audio comprimida a Groq. No lo uses con grabaciones que
  no puedas compartir con un tercero.
- El material y los resultados quedan en `<video>.longcut/` y están excluidos de git.
  Nunca subas material de clientes a un fork.

## Licencia

[MIT](LICENSE)
