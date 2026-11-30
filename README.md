# A Jornada da Freira

Um jogo de plataforma 2D criado durante uma maratona de desenvolvimento de jogos da UFRGS, inspirado em *Castlevania: Symphony of the Night*. Guie a freira por 8 fases cheias de monstros e espinhos, colete as relíquias escondidas e chegue ao portal de cada fase.

> **Nota:** este projeto é um fork do mesmo jogo apresentado na gamejam da UFRGS, reescrito em Python.

![Captura de tela do jogo](screenshots/fst.png)

## Objetivo

- Chegue ao **portal** para passar para a próxima fase.
- Cada fase esconde uma **relíquia**. Colete as 8 para ver o final bom; terminar o jogo sem todas leva ao final ruim.
- As moedas dão pontos e servem de munição para o superpoder.
- Encostar em um monstro ou em um espinho reinicia a fase e custa uma vida. Quando as vidas acabam, é fim de jogo e o progresso salvo é apagado.

## Controles

| Tecla | Ação |
| --- | --- |
| `A` `D` / `←` `→` | Andar |
| `W` / `Espaço` / `↑` | Pular (segure para pular mais alto) |
| `S` / `↓` | Olhar para baixo |
| `Z` | Soco: quebra blocos e derrota monstros ao lado (ou abaixo) |
| `X` | Superpoder: arremessa um objeto (custa 10 moedas, 20 no difícil) |
| `R` | Reiniciar a fase |
| `Esc` | Menu de pausa |
| `Enter` | Confirmar nos menus |

## Regras

| Evento | Efeito |
| --- | --- |
| Moeda | +25 a 50 pontos |
| Monstro derrotado | +50 pontos |
| Relíquia | +300 pontos |
| Fase completa | +250 pontos e +1 vida |
| Morrer ou reiniciar | Perde os pontos e a relíquia da fase, −100 pontos |

O jogo começa com 3 vidas. No modo **difícil**, os monstros andam duas vezes mais rápido e qualquer colisão encerra o jogo. O menu de configurações também tem um **modo Deus** (vidas e objetos infinitos), uma opção para silenciar a música e outra para apagar o progresso salvo.

Há 3 espaços para salvar o jogo. Salve pelo menu de pausa e retome a partida com **Continuar** no menu principal.

## Fases

| | |
| :---: | :---: |
| ![Fase 2](screenshots/fase2.png) Fase 2 | ![Fase 3](screenshots/fase3.png) Fase 3 |
| ![Fase 4](screenshots/fase4.png) Fase 4 | ![Fase 5](screenshots/fase5.png) Fase 5 |
| ![Fase 6](screenshots/fase6.png) Fase 6 | ![Fase 7](screenshots/fase7.png) Fase 7 |
| ![Fase 8](screenshots/fase8.png) Fase 8 | |

## Como rodar

É preciso ter o Python 3 instalado.

```
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Estrutura do projeto

```
main.py            código do jogo
mapa1.txt ...      as 8 fases
images/            personagens, cenários e telas
sfx/               efeitos sonoros
music/             músicas
screenshots/       imagens deste documento
```

## Criando fases

Cada fase é um arquivo de texto com 30 linhas de 60 caracteres. Os mapas são lidos em ordem (`mapa1.txt`, `mapa2.txt`, ...) até faltar um número, então basta criar `mapa9.txt` para adicionar uma fase. Se existir `images/fundo9.png`, ele vira o cenário da nova fase; caso contrário, o jogo usa `fundo1.png`.

| Caractere | Significado |
| --- | --- |
| `#` | Parede |
| `B` | Bloco quebrável (vira moeda ao ser quebrado) |
| `C` | Moeda |
| `X` | Espinho |
| `Z` | Monstro (máximo de 15 por fase) |
| `J` | Posição inicial do jogador |
| `P` | Portal |
| `H` | Relíquia |
| espaço | Ar |

## Tecnologia

O jogo é feito em Python com a [raylib](https://www.raylib.com/), uma biblioteca simples para criação de jogos, usada por meio do [pacote raylib para Python](https://pypi.org/project/raylib/).
