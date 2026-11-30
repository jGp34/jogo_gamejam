"""A Jornada da Freira - versao em Python do jogo feito para a gamejam UFRGS.

Port da versao original em C (main.c, no historico do git) usando pyray
(bindings Python da raylib). A logica do jogo foi mantida igual a versao em C:
mesmos mapas, mesma fisica por quadro, mesmas colisoes por posicao no mapa,
mesma pontuacao e mesmo formato de save.
"""
import os
import random

import pyray as rl

LARGURA = 1200  # Largura da tela
ALTURA = 800  # Altura da tela, na partida sao 200 de HUD e 600 do jogo no meio
NUMERO_SAVES = 3  # Numero de saves do jogo
DIMENSOES_SAVE = 300  # Dimensoes padroes da textura dos saves
HUD = 100  # HUD dentro da partida, 100 na parte superior e 100 na inferior
LINHAS = 30  # Linhas dos mapas
COLUNAS = 60  # Colunas dos mapas
QUADRADO = 20  # Tamanho de cada posicao do mapa em pixels
GRAVIDADE = 5  # Gravidade padrao
VELOCIDADE_PULO = 5  # Quanto o personagem sobe por quadro durante um pulo
MAX_PULO = 140  # Altura maxima total de um pulo
VELOCIDADE_MOVIMENTO = 4  # Velocidade do movimento horizontal
TEMPO_AVISO = 600  # Quadros entre cada aviso na tela de Controles
VIDA_TOTAL_INICIAL = 3  # Vidas antes de um game over
MAX_MONSTROS = 15  # Numero maximo de monstros por mapa
VELOCIDADE_MONSTROS_PADRAO = 1  # Velocidade padrao dos monstros
MONSTROS_NOVO_SENTIDO = 300  # Quadros ate um novo sentido aleatorio do monstro
MAX_OBJETOS = 3  # Numero maximo de objetos arremessados por vez
VELOCIDADE_OBJETO = 4  # Velocidade do objeto arremessado
COLETAVEIS_PARA_OBJETO = 10  # Coletaveis necessarios para um objeto
PONTOS_MORTE = -100  # Pontuacao ao morrer ou reiniciar
PONTOS_MONSTRO = 50  # Pontuacao ao matar monstros
NOME_DO_JOGO = "A Jornada da Freira"

SOLIDOS = ("#", "B")  # Blocos que bloqueiam o jogador e os monstros
BARREIRAS_OBJETO = ("#", "X")  # Blocos que destroem objetos arremessados
FIM_DE_ARQUIVO = "\xff"  # O que fgetc devolve (como char) ao passar do fim do arquivo em C

# Posicoes Y das 6 opcoes dos menus (os valores em C sao doubles truncados para int)
Y_MENU_PRINCIPAL = [int(ALTURA * f / 10) for f in (1.75, 3.25, 4.75, 6.25, 7.75, 9.25)]
Y_MENU = [int(ALTURA * f / 10) for f in (1, 2.5, 4, 5.5, 7, 8.5)]
TECLAS_CONTROLES = (
    rl.KEY_W, rl.KEY_A, rl.KEY_S, rl.KEY_D, rl.KEY_LEFT, rl.KEY_RIGHT, rl.KEY_UP, rl.KEY_DOWN,
    rl.KEY_SPACE, rl.KEY_ENTER, rl.KEY_Z, rl.KEY_R, rl.KEY_X, rl.KEY_ESCAPE,
)
TOKENS_SAVE = 5 + MAX_MONSTROS * 6 + 14 + MAX_OBJETOS * 5 + 3 + 4  # Valores apos o mapa no arquivo de save


class FecharJanela(Exception):
    """Levantada quando o botao de fechar da janela e clicado."""


class Retangulo:
    """Equivalente mutavel ao Rectangle da raylib."""

    __slots__ = ("x", "y", "width", "height")

    def __init__(self, x=0, y=0, width=0, height=0):
        self.x, self.y, self.width, self.height = x, y, width, height

    def zera(self):
        self.x = self.y = self.width = self.height = 0


def colide(a, b):
    """Mesmo teste de CheckCollisionRecs."""
    return a.x < b.x + b.width and a.x + a.width > b.x and a.y < b.y + b.height and a.y + a.height > b.y


def remover(arquivo):
    try:
        os.remove(arquivo)
    except OSError:
        pass


class Mapa:
    """Matriz LINHAS x COLUNAS guardada de forma contigua, como char[LINHAS][COLUNAS] em C.

    Os acessos recebem coordenadas em pixels da tela e convertem para linha/coluna
    com divisao truncada para zero, como o C fazia em cada expressao
    posicoesDaTela[(y - HUD) / QUADRADO][x / QUADRADO].
    """

    def __init__(self):
        self.c = [" "] * (LINHAS * COLUNAS)

    def _indice(self, y, x):
        return int((y - HUD) / QUADRADO) * COLUNAS + int(x / QUADRADO)

    def em(self, y, x):
        i = self._indice(y, x)
        return self.c[i] if 0 <= i < len(self.c) else "\0"

    def poe(self, y, x, caractere):
        i = self._indice(y, x)
        if 0 <= i < len(self.c):
            self.c[i] = caractere


class Monstro:
    def __init__(self):
        self.sentido = 0  # Sentido para qual o monstro se movimenta, 1 ou -1
        self.contador = 0  # Contagem para que o sentido do monstro mude
        self.velocidade = 0  # Distancia que o monstro se move a cada quadro
        self.corpo = Retangulo()


class Jogador:
    def __init__(self):
        self.corpo = Retangulo(0, 0, QUADRADO, QUADRADO)
        self.objetos = [Retangulo() for _ in range(MAX_OBJETOS)]
        self.sentido_objetos = ["s"] * MAX_OBJETOS
        self.objetos_arremessados = 0
        self.vida = 0  # Colisoes restantes antes de reiniciar a fase
        self.vida_total = 0  # Vidas antes do game over
        self.velocidade_pulo = VELOCIDADE_PULO
        self.velocidade = VELOCIDADE_MOVIMENTO
        self.pulo = self.pulo_max = self.pulo_aux = 0
        self.coletaveis = 0
        self.pontuacao = self.pontuacao_fase_atual = 0
        self.fase_atual = 1
        self.reliquias = self.reliquia_fase_atual = 0
        self.contador = 0  # Contagem para animacoes
        self.direcao = -1  # -1 ou 1, serve para virar a textura
        self.modo_deus = 0  # Vidas infinitas, projeteis infinitos
        self.sentido = "d"  # 'd', 'e' ou 'b': para onde o jogador esta virado e dara o soco


class Saves:
    def __init__(self):
        self.contador = 0  # Contador de cada quadro da animacao
        self.lido = 0  # Se o save ja foi lido
        self.opcao = 1
        self.atual = ""  # Nome do arquivo do save selecionado
        self.textura = [Retangulo(0, 0, DIMENSOES_SAVE, DIMENSOES_SAVE) for _ in range(NUMERO_SAVES)]


class Jogo:
    def __init__(self):
        rl.set_trace_log_level(rl.LOG_WARNING)
        rl.init_window(LARGURA, ALTURA, NOME_DO_JOGO)
        rl.init_audio_device()
        rl.set_target_fps(60)
        rl.set_exit_key(rl.KEY_NULL)  # ESC e usado pelos menus, nao para fechar a janela

        tex = rl.load_texture
        self.fundo = None
        self.tex_controles = tex("./images/controles.png")
        self.tex_save = tex("./images/save.png")
        self.tex_seta = tex("./images/seta.png")
        self.tex_bloco_normal = tex("./images/blocoNormal.png")
        self.tex_bloco_quebravel = tex("./images/blocoQuebravel.png")
        self.tex_bloco_espinho = tex("./images/blocoEspinho.png")
        self.tex_coletavel = tex("./images/coletavel.png")
        self.tex_pontos = tex("./images/pontos.png")
        self.tex_vida = tex("./images/vida.png")
        self.tex_monstro1 = tex("./images/monstro1.png")
        self.tex_game_over = tex("./images/gameOver.png")
        self.tex_level_complete = tex("./images/levelComplete.png")
        self.tex_final_bom = tex("./images/finalBom.png")
        self.tex_final_ruim = tex("./images/finalRuim.png")
        self.tex_jogador = tex("./images/jogador.png")
        self.tex_portal = tex("./images/portal.png")
        self.tex_reliquia = tex("./images/reliquia.png")
        self.tex_objeto = tex("./images/objeto.png")
        self.tex_soco = tex("./images/soco.png")
        self.tex_blocos = {
            "#": self.tex_bloco_normal,
            "B": self.tex_bloco_quebravel,
            "C": self.tex_coletavel,
            "X": self.tex_bloco_espinho,
        }

        self.crumbling_castle = rl.load_music_stream("./music/crumbling_castle.mp3")
        self.intrasport = rl.load_music_stream("./music/intrasport.mp3")

        som = rl.load_sound
        self.som_selecionar = som("./sfx/selecionar.mp3")
        self.som_introducao = som("./sfx/introducao.mp3")
        self.som_novo_jogo = som("./sfx/novoJogo.mp3")
        self.som_continuar = som("./sfx/continuar.mp3")
        self.som_config = som("./sfx/config.mp3")
        self.som_skins = som("./sfx/skins.mp3")
        self.som_placar = som("./sfx/placar.mp3")
        self.som_sair = som("./sfx/sair.mp3")
        self.som_voltar = som("./sfx/voltar.mp3")
        self.som_falha_abrir_mapa = som("./sfx/falhaAbrirMapa.mp3")
        self.som_game_over1 = som("./sfx/gameOver1.mp3")
        self.som_game_over2 = som("./sfx/gameOver2.mp3")
        self.som_level_complete = som("./sfx/levelComplete.mp3")
        self.som_coletar_reliquia = som("./sfx/coletarReliquia.mp3")
        self.som_coletar_coletavel = som("./sfx/coletarColetavel.mp3")
        self.som_fim_bom = som("./sfx/fimBom.mp3")
        self.som_fim_ruim = som("./sfx/fimRuim.mp3")
        self.som_socar = som("./sfx/soco.mp3")
        self.som_arremessar_objeto = som("./sfx/arremessarObjeto.mp3")
        self.som_falha_objeto = som("./sfx/falhaObjeto.mp3")
        self.som_morte = som("./sfx/jogadorMorte.mp3")
        self.som_monstros_morte = som("./sfx/monstrosMorte.mp3")
        self.som_quebrar_blocos = som("./sfx/quebrarBlocos.mp3")
        self.som_selec_saves = [som(f"./sfx/selecSave{i}.mp3") for i in range(1, NUMERO_SAVES + 1)]

        self.jogador = Jogador()
        self.monstros = [Monstro() for _ in range(MAX_MONSTROS)]
        self.saves = Saves()
        self.portal_pos = Retangulo(0, 0, QUADRADO, QUADRADO)
        self.portal_contador = 0
        self.reliquia = Retangulo()
        self.mapa = Mapa()

        self.fechar = 0
        self.musica = 1  # 1 = musica tocando, 0 = mutada
        self.opcao = 1
        self.iniciou = 0
        self.continuar_menu = 0
        self.comeco = 0
        self.ler_mapa = 0
        self.monstros_no_mapa = 0
        self.contador_textura = 0
        self.dificuldade = 1  # 1 = facil, 2 = dificil
        self.mapa_atual = ""

        # Conta quantos mapas existem ate o seguinte nao poder ser aberto
        self.numero_de_mapas = 0
        while os.path.isfile(f"mapa{self.numero_de_mapas + 1}.txt"):
            self.numero_de_mapas += 1

    def fim_desenho(self):
        """EndDrawing, mais a saida pelo botao de fechar da janela."""
        rl.end_drawing()
        if rl.window_should_close():
            raise FecharJanela

    def tocar_musica(self, som):
        if self.musica == 1:
            if not rl.is_music_stream_playing(som):  # play_music_stream reinicia a musica do comeco
                rl.play_music_stream(som)
            rl.update_music_stream(som)

    @staticmethod
    def selecionador_menus(opcao, opcao_max):
        """Navega um menu com W/S ou as setas, de 1 ate opcao_max."""
        if (rl.is_key_pressed(rl.KEY_UP) or rl.is_key_pressed(rl.KEY_W)) and opcao > 1:
            opcao -= 1
        elif (rl.is_key_pressed(rl.KEY_DOWN) or rl.is_key_pressed(rl.KEY_S)) and opcao < opcao_max:
            opcao += 1
        return opcao

    @staticmethod
    def texto_centralizado(texto, y, tamanho, cor):
        rl.draw_text(texto, LARGURA // 2 - rl.measure_text(texto, tamanho) // 2, y, tamanho, cor)

    # ------------------------------------------------------------------
    # Telas de controles e configuracoes
    # ------------------------------------------------------------------
    def controles(self, som):
        """Mostra a tela de controles, repetindo um aviso a cada 10 segundos, ate uma tecla ser apertada."""
        k = TEMPO_AVISO  # Comeca em 600 para que o audio seja tocado imediatamente
        while not any(rl.is_key_pressed(tecla) for tecla in TECLAS_CONTROLES):
            if k == TEMPO_AVISO:
                rl.play_sound(self.som_introducao)
                k = 0
            k += 1
            rl.begin_drawing()
            self.tocar_musica(som)
            rl.draw_texture(self.tex_controles, 0, 0, rl.RAYWHITE)
            self.fim_desenho()
        rl.play_sound(self.som_selecionar)
        self.fim_desenho()
        return 1

    def config(self):
        """Menu de configuracoes: voltar, controles, dificuldade, musica, modo Deus e formatar."""
        config = 1
        opcao_config = 1
        self.fim_desenho()
        while config == 1:
            rl.begin_drawing()
            self.tocar_musica(self.intrasport)
            rl.clear_background(rl.BLACK)
            for y in Y_MENU:
                rl.draw_rectangle(LARGURA // 8, y, LARGURA * 6 // 8, ALTURA // 12, rl.LIME)
            rl.draw_rectangle(LARGURA // 8, Y_MENU[opcao_config - 1], LARGURA * 6 // 8, ALTURA // 12, rl.DARKGREEN)
            if rl.is_key_pressed(rl.KEY_ENTER):
                rl.play_sound(self.som_selecionar)
                if opcao_config == 1:  # Voltar
                    config = 0
                elif opcao_config == 2:  # Controles
                    self.fim_desenho()
                    self.controles(self.intrasport)
                elif opcao_config == 3:  # Dificuldade (dificil: monstros 2x mais rapidos e vida = 1)
                    self.dificuldade = 2 if self.dificuldade == 1 else 1
                    self.jogador.vida -= 1  # Reinicia o mapa
                elif opcao_config == 4:  # Mutar/desmutar musica
                    self.musica = 0 if self.musica == 1 else 1
                elif opcao_config == 5:  # Modo Deus
                    self.jogador.modo_deus = 1 if self.jogador.modo_deus == 0 else 0
                elif opcao_config == 6:  # Formatar saves e placar
                    for i in range(1, NUMERO_SAVES + 1):
                        remover(f"save{i}.txt")
            self.texto_centralizado("Voltar", Y_MENU[0], 60, rl.WHITE)
            self.texto_centralizado("Controles", Y_MENU[1], 60, rl.WHITE)
            self.texto_centralizado("Dificuldade", Y_MENU[2], 60, rl.WHITE)
            self.texto_centralizado("Mutar/Desmutar Musica", Y_MENU[3], 60, rl.WHITE)
            self.texto_centralizado("Modo Deus", Y_MENU[4], 60, rl.WHITE)
            self.texto_centralizado("Formatar Saves e Placar", Y_MENU[5], 60, rl.WHITE)
            self.texto_centralizado("Aviso! Mudar a dificuldade reinicia o mapa!", int(ALTURA * 9.5 / 10), 30, rl.RED)
            if rl.is_key_pressed(rl.KEY_ESCAPE):  # ESC tambem sai das configuracoes
                config = 0
            opcao_config = self.selecionador_menus(opcao_config, 6)
            self.fim_desenho()

    # ------------------------------------------------------------------
    # Menu principal
    # ------------------------------------------------------------------
    def executar(self):
        try:
            while self.fechar == 0:
                self.menu_principal()
        except FecharJanela:
            pass
        rl.close_audio_device()
        rl.close_window()

    def menu_principal(self):
        if self.iniciou == 0:  # Tela de controles, exibida uma unica vez ao iniciar o jogo
            self.iniciou = self.controles(self.intrasport)
        rl.begin_drawing()
        rl.clear_background(rl.BLACK)
        largura_titulo = rl.measure_text(NOME_DO_JOGO, 80)
        y_titulo = int(ALTURA * 0.25 / 10)
        rl.draw_rectangle(LARGURA // 2 - largura_titulo // 2, y_titulo, largura_titulo, ALTURA // 10, rl.BLUE)
        rl.draw_text(NOME_DO_JOGO, LARGURA // 2 - largura_titulo // 2, y_titulo, 80, rl.WHITE)
        for y in Y_MENU_PRINCIPAL:
            rl.draw_rectangle(LARGURA // 8, y, LARGURA * 6 // 8, ALTURA // 12, rl.RED)

        selecionado = rl.Color(80, 3, 6, 255)

        def destaca(opcao):
            rl.draw_rectangle(LARGURA // 8, Y_MENU_PRINCIPAL[opcao - 1], LARGURA * 6 // 8, ALTURA // 12, selecionado)

        enter = rl.is_key_pressed(rl.KEY_ENTER)
        opcao_continuar = 0
        if self.opcao in (1, 2):
            if self.opcao == 2:  # Continuar Jogo
                destaca(2)
                if enter:
                    rl.play_sound(self.som_selecionar)
                    rl.play_sound(self.som_continuar)
                    opcao_continuar = 1  # Os dados sao tirados do save e nao do mapa
            if self.opcao == 1 or opcao_continuar == 1:  # Novo Jogo (Continuar cai aqui, como no switch em C)
                destaca(1)
                if enter:
                    self.fim_desenho()
                    if opcao_continuar == 0:
                        rl.play_sound(self.som_selecionar)
                        rl.play_sound(self.som_novo_jogo)
                    self.selecao_de_save(opcao_continuar)
        elif self.opcao == 3:  # Configuracoes
            destaca(3)
            if enter:
                rl.play_sound(self.som_selecionar)
                rl.play_sound(self.som_config)
                self.config()
        elif self.opcao == 4:  # Skins (nao implementado na versao original)
            destaca(4)
            if enter:
                rl.play_sound(self.som_selecionar)
                rl.play_sound(self.som_skins)
        elif self.opcao == 5:  # Placar (nao implementado na versao original)
            destaca(5)
            if enter:
                rl.play_sound(self.som_selecionar)
                rl.play_sound(self.som_placar)
        elif self.opcao == 6:  # Sair
            destaca(6)
            if enter:
                rl.play_sound(self.som_sair)
                rl.play_sound(self.som_selecionar)
                rl.wait_time(2)  # Tempo para a mensagem de despedida ser tocada
                self.fechar = 1

        for texto, y in zip(("Novo Jogo", "Continuar", "Config", "Skins", "Placar", "Sair"), Y_MENU_PRINCIPAL):
            self.texto_centralizado(texto, y, 60, rl.WHITE)
        self.opcao = self.selecionador_menus(self.opcao, 6)
        self.tocar_musica(self.intrasport)
        self.fim_desenho()

    # ------------------------------------------------------------------
    # Selecao de save
    # ------------------------------------------------------------------
    def selecao_de_save(self, opcao_continuar):
        saves = self.saves
        self.continuar_menu = 1
        saves.opcao = 1
        saves.contador = 0  # Tempo entre cada mudanca da animacao dos saves
        partida = 0  # Quando 1, o save escolhido nao pode mais ser mudado
        self.comeco = 0  # Quadros da animacao mostrados; em 6 a partida comeca
        saves.lido = 0
        while self.continuar_menu == 1:
            self.tocar_musica(self.intrasport)
            rl.begin_drawing()
            rl.clear_background(rl.BLACK)
            self.texto_centralizado("Escolha um save para jogar!", int(ALTURA * 0.25 / 10), 60, rl.RAYWHITE)
            x_saves = (LARGURA // 16, LARGURA * 3 // 8, LARGURA * 11 // 16)
            for i, x in enumerate(x_saves):
                texto = f"Save {i + 1}"
                rl.draw_text(texto, x + DIMENSOES_SAVE // 2 - rl.measure_text(texto, 30) // 2, int(ALTURA * 2.6 / 10), 30, rl.RED)
            for i, x in enumerate(x_saves):
                t = saves.textura[i]
                rl.draw_texture_rec(self.tex_save, rl.Rectangle(t.x, t.y, t.width, t.height), rl.Vector2(x, ALTURA * 3.2 / 10), rl.WHITE)
            rl.draw_rectangle(0, ALTURA * 15 // 16, LARGURA * 7 // 16, ALTURA * 15 // 16, rl.GRAY)

            if (rl.is_key_pressed(rl.KEY_RIGHT) or rl.is_key_pressed(rl.KEY_D)) and saves.opcao < 3 and partida == 0:
                saves.opcao += 1
            elif (rl.is_key_pressed(rl.KEY_LEFT) or rl.is_key_pressed(rl.KEY_A)) and (saves.opcao > 1 and saves.opcao != 4) and partida == 0:
                saves.opcao -= 1
            elif (rl.is_key_pressed(rl.KEY_DOWN) or rl.is_key_pressed(rl.KEY_S)) and partida == 0:
                saves.opcao = 4  # Opcao 4 e voltar, na parte inferior da tela
            elif (rl.is_key_pressed(rl.KEY_UP) or rl.is_key_pressed(rl.KEY_W)) and saves.opcao == 4 and partida == 0:
                saves.opcao = 2

            y_seta = int(ALTURA * 6.5 / 10)
            if saves.opcao == 1:
                rl.draw_texture(self.tex_seta, LARGURA * 41 // 240, y_seta, rl.WHITE)
            elif saves.opcao == 2:
                rl.draw_texture(self.tex_seta, LARGURA * 29 // 60, y_seta, rl.WHITE)
            elif saves.opcao == 3:
                rl.draw_texture(self.tex_seta, LARGURA * 191 // 240, y_seta, rl.WHITE)
            elif saves.opcao == 4:
                rl.draw_rectangle(0, ALTURA * 15 // 16, LARGURA * 7 // 16, ALTURA * 15 // 16, rl.RAYWHITE)
            rl.draw_text("Selecione para voltar", 10, ALTURA * 15 // 16, 40, rl.GOLD)

            if (rl.is_key_pressed(rl.KEY_ENTER) or partida == 1) and saves.opcao != 4:
                partida = 1
                rl.play_sound(self.som_selecionar)
                if saves.lido == 0:
                    saves.atual = f"save{saves.opcao}.txt"
                    rl.play_sound(self.som_selec_saves[saves.opcao - 1])
                    if not (opcao_continuar == 1 and self.carregar_save()):
                        remover(saves.atual)
                        self.novo_save()
                    self.mapa_atual = f"mapa{self.jogador.fase_atual}.txt"
                    saves.lido = 1
                saves.contador += 1
                if saves.contador == 10:  # Atualiza a textura a cada dez quadros
                    saves.contador = 0
                    saves.textura[saves.opcao - 1].x += DIMENSOES_SAVE
                    self.comeco += 1
                while self.comeco == 6:  # Ultimo quadro da animacao mostrado: comeca a partida
                    self.partida()
            elif rl.is_key_pressed(rl.KEY_ENTER) and saves.opcao == 4 and partida == 0:
                self.continuar_menu = 0
                rl.play_sound(self.som_voltar)
                rl.play_sound(self.som_selecionar)
            self.fim_desenho()

    def novo_save(self):
        j = self.jogador
        j.vida_total = VIDA_TOTAL_INICIAL
        j.pontuacao = 0
        j.reliquias = 0
        j.fase_atual = 1
        j.vida = 0  # Comeca em 0 para garantir a leitura do mapa depois

    def carregar_fundo(self):
        if self.fundo is not None:
            rl.unload_texture(self.fundo)
        self.fundo = rl.load_texture(f"./images/fundo{self.jogador.fase_atual}.png")
        if self.fundo.id <= 0:  # Sem fundo para a fase, usa o fundo1
            self.fundo = rl.load_texture("./images/fundo1.png")

    def carregar_save(self):
        """Le o save atual. Retorna False se ele nao existir ou estiver incompleto."""
        try:
            with open(self.saves.atual, encoding="latin-1") as f:
                conteudo = f.read()
        except OSError:
            return False
        tamanho_mapa = LINHAS * COLUNAS
        tokens = conteudo[tamanho_mapa:].split()
        if len(conteudo) < tamanho_mapa or len(tokens) < TOKENS_SAVE:
            return False
        valores = iter(tokens)

        def inteiro():
            return int(next(valores))

        def real():
            return int(float(next(valores)))

        j = self.jogador
        self.mapa.c = list(conteudo[:tamanho_mapa])
        self.monstros_no_mapa = inteiro()
        self.dificuldade = inteiro()
        self.musica = inteiro()
        self.contador_textura = inteiro()
        j.modo_deus = inteiro()
        for m in self.monstros:
            m.sentido = inteiro()
            m.contador = inteiro()
            m.corpo.x, m.corpo.y, m.corpo.width, m.corpo.height = real(), real(), real(), real()
            m.velocidade = VELOCIDADE_MONSTROS_PADRAO * self.dificuldade
        j.corpo.x, j.corpo.y = real(), real()
        j.sentido = next(valores)
        (j.vida_total, j.pulo_aux, j.coletaveis, j.pontuacao, j.pontuacao_fase_atual, j.reliquias,
         j.reliquia_fase_atual, j.fase_atual, j.objetos_arremessados, j.direcao, j.contador) = (inteiro() for _ in range(11))
        for i, o in enumerate(j.objetos):
            o.x, o.y, o.width, o.height = real(), real(), real(), real()
            j.sentido_objetos[i] = next(valores)
        self.portal_pos.x, self.portal_pos.y = real(), real()
        self.portal_contador = inteiro()
        r = self.reliquia
        r.x, r.y, r.width, r.height = real(), real(), real(), real()
        j.vida = 1  # Permite que o loop da partida ocorra sem ler o mapa
        self.ler_mapa = 1
        self.carregar_fundo()
        return True

    def salvar_jogo(self):
        j = self.jogador
        with open(self.saves.atual, "w", encoding="latin-1") as f:
            f.write("".join(self.mapa.c))  # Mapa sem quebras de linha
            f.write("\n")
            f.write(f"{self.monstros_no_mapa} {self.dificuldade} {self.musica} {self.contador_textura} {j.modo_deus}\n")
            for m in self.monstros:
                c = m.corpo
                f.write(f"{m.sentido} {m.contador} {c.x:f} {c.y:f} {c.width:f} {c.height:f}\n")
            f.write(f"{j.corpo.x:f} {j.corpo.y:f} {j.sentido} {j.vida_total} {j.pulo_aux} {j.coletaveis} "
                    f"{j.pontuacao} {j.pontuacao_fase_atual} {j.reliquias} {j.reliquia_fase_atual} "
                    f"{j.fase_atual} {j.objetos_arremessados} {j.direcao} {j.contador}\n")
            for o, sentido in zip(j.objetos, j.sentido_objetos):
                f.write(f"{o.x:f} {o.y:f} {o.width:f} {o.height:f} {sentido}\n")
            f.write(f"{self.portal_pos.x:f} {self.portal_pos.y:f} {self.portal_contador}\n")
            r = self.reliquia
            f.write(f"{r.x:f} {r.y:f} {r.width:f} {r.height:f}\n")

    # ------------------------------------------------------------------
    # Partida
    # ------------------------------------------------------------------
    def partida(self):
        rl.stop_music_stream(self.intrasport)
        j = self.jogador
        if j.vida == 0:  # Fase reiniciada ou nova: o mapa precisa ser lido
            self.ler_mapa = 0
        j.vida = 1  # Numero de ataques que o jogador pode tomar antes de reiniciar a fase
        while j.vida > 0:
            if self.ler_mapa == 0:
                self.carregar_mapa()
            self.quadro_da_partida()

    def carregar_mapa(self):
        try:
            with open(self.mapa_atual, encoding="latin-1") as f:
                texto = f.read()
        except OSError:
            rl.play_sound(self.som_falha_abrir_mapa)
            self.comeco = 0
            self.continuar_menu = 0
            return
        j = self.jogador
        caracteres = iter(texto)
        self.monstros_no_mapa = 0
        for lin in range(LINHAS):
            for col in range(COLUNAS + 1):
                ch = next(caracteres, FIM_DE_ARQUIVO)
                if col == COLUNAS:  # Fim da linha: \n ignorado
                    continue
                x, y = col * QUADRADO, HUD + lin * QUADRADO
                if ch == "Z":
                    if self.monstros_no_mapa < MAX_MONSTROS:
                        m = self.monstros[self.monstros_no_mapa]
                        m.corpo.x, m.corpo.y, m.corpo.width, m.corpo.height = x, y, QUADRADO, QUADRADO
                        m.velocidade = VELOCIDADE_MONSTROS_PADRAO * self.dificuldade
                        m.contador = MONSTROS_NOVO_SENTIDO  # Garante um sentido inicial aleatorio
                        self.monstros_no_mapa += 1
                    ch = " "
                elif ch == "J":
                    j.corpo.x, j.corpo.y = x, y
                    ch = " "
                elif ch == "P":
                    self.portal_pos.x, self.portal_pos.y = x, y
                    ch = " "
                elif ch == "H":
                    r = self.reliquia
                    r.x, r.y, r.width, r.height = x, y, QUADRADO, QUADRADO
                    ch = " "
                self.mapa.c[lin * COLUNAS + col] = ch
        for m in self.monstros[self.monstros_no_mapa:]:  # Zera os monstros inexistentes
            m.corpo.zera()
            m.sentido = 0
            m.contador = 0
        self.ler_mapa = 1
        j.pulo_aux = 0  # A gravidade so e aplicada enquanto nao esta pulando
        j.pulo = 0  # Nao pode pular antes de atingir o solo
        j.pulo_max = 0
        j.sentido = "d"
        j.coletaveis = 0
        j.pontuacao_fase_atual = 0
        j.reliquia_fase_atual = 0
        j.objetos_arremessados = MAX_OBJETOS  # zera_objeto desconta MAX_OBJETOS logo abaixo
        self.portal_contador = 0
        j.contador = 0
        j.direcao = -1
        self.contador_textura = 0
        self.carregar_fundo()
        for i in range(MAX_OBJETOS):
            self.zera_objeto(i)

    def zera_objeto(self, i):
        j = self.jogador
        j.objetos[i].zera()
        j.objetos_arremessados -= 1
        j.sentido_objetos[i] = "s"

    def mover_monstro(self, monstro):
        """Move o monstro no seu sentido, sorteando um novo a cada MONSTROS_NOVO_SENTIDO quadros
        e invertendo-o diante de paredes ou de um buraco a frente."""
        if monstro.contador >= MONSTROS_NOVO_SENTIDO:
            monstro.sentido = random.choice((-1, 1))
            monstro.contador = 0
        c, v, em = monstro.corpo, monstro.velocidade, self.mapa.em
        if (em(c.y + QUADRADO, c.x) == " " or em(c.y + QUADRADO, c.x + QUADRADO + v) == " "
                or em(c.y, c.x + QUADRADO + v) in ("#", "B", "X") or em(c.y, c.x - v) in ("#", "B", "X")):
            monstro.sentido *= -1
        c.x += v * monstro.sentido
        monstro.contador += 1

    def perder_vida(self):
        """Colisao com monstro ou espinho: reinicia a fase e desconta vida, pontos e reliquia da fase."""
        j = self.jogador
        j.vida -= 1
        if self.dificuldade == 1:
            j.vida_total -= 1
        else:  # Dificil: game over instantaneo
            j.vida_total = 0
        j.pontuacao += PONTOS_MORTE - j.pontuacao_fase_atual
        if j.reliquia_fase_atual == 1:
            j.reliquias -= 1
        rl.play_sound(self.som_morte)

    def matar_monstro(self, monstro):
        j = self.jogador
        monstro.corpo.zera()
        j.pontuacao += PONTOS_MONSTRO
        j.pontuacao_fase_atual += PONTOS_MONSTRO
        rl.play_sound(self.som_monstros_morte)

    def quebrar_bloco(self, y, x):
        """Transforma o bloco quebravel em (y, x) num coletavel. Retorna se havia um bloco."""
        if self.mapa.em(y, x) != "B":
            return False
        self.mapa.poe(y, x, "C")
        rl.play_sound(self.som_quebrar_blocos)
        return True

    def coletar(self, y, x):
        if self.mapa.em(y, x) != "C":
            return
        j = self.jogador
        j.coletaveis += 1
        pontos = random.randint(25, 50)
        j.pontuacao += pontos
        j.pontuacao_fase_atual += pontos
        rl.play_sound(self.som_coletar_coletavel)
        self.mapa.poe(y, x, " ")

    def quadro_da_partida(self):
        j, c, em, Q = self.jogador, self.jogador.corpo, self.mapa.em, QUADRADO
        rl.begin_drawing()
        rl.draw_texture(self.fundo, 0, HUD, rl.WHITE)
        for lin in range(LINHAS):
            for col in range(COLUNAS):
                tex = self.tex_blocos.get(self.mapa.c[lin * COLUNAS + col])
                if tex is not None:
                    rl.draw_texture(tex, col * Q, HUD + lin * Q, rl.WHITE)
        rl.draw_texture(self.tex_reliquia, self.reliquia.x, self.reliquia.y, rl.WHITE)
        rl.draw_texture_rec(self.tex_portal, rl.Rectangle(20 * (self.portal_contador // 5), 0, Q, Q),
                            rl.Vector2(self.portal_pos.x, self.portal_pos.y), rl.WHITE)
        self.portal_contador += 1
        self.contador_textura += 1

        # Monstros
        for m in self.monstros[:self.monstros_no_mapa]:
            rl.draw_texture_rec(self.tex_monstro1,
                                rl.Rectangle(Q * (self.contador_textura // 10), 0, m.corpo.width * m.sentido, m.corpo.height),
                                rl.Vector2(m.corpo.x, m.corpo.y), rl.WHITE)
            self.mover_monstro(m)
            if colide(c, m.corpo):
                self.perder_vida()
            for i in range(MAX_OBJETOS):
                if colide(j.objetos[i], m.corpo):  # Objeto arremessado atingiu o monstro
                    self.matar_monstro(m)
                    self.zera_objeto(i)

        direita = rl.is_key_down(rl.KEY_D) or rl.is_key_down(rl.KEY_RIGHT)
        esquerda = rl.is_key_down(rl.KEY_A) or rl.is_key_down(rl.KEY_LEFT)
        baixo = rl.is_key_down(rl.KEY_S) or rl.is_key_down(rl.KEY_DOWN)

        # Movimento horizontal: entre 2 linhas testa as duas, senao so uma
        if c.y % Q != 0:
            if direita and em(c.y, c.x + Q) not in SOLIDOS and em(c.y + Q, c.x + Q) not in SOLIDOS:
                c.x += j.velocidade
            elif esquerda and em(c.y, c.x - j.velocidade) not in SOLIDOS and em(c.y + Q, c.x - j.velocidade) not in SOLIDOS:
                c.x -= j.velocidade
        else:
            if direita and em(c.y, c.x + Q) not in SOLIDOS:
                c.x += j.velocidade
            elif esquerda and em(c.y, c.x - j.velocidade) not in SOLIDOS:
                c.x -= j.velocidade

        # Virar para os lados
        if baixo:
            j.contador += 1
            j.sentido = "b"
        elif direita:
            j.contador += 1
            j.sentido = "d"
            j.direcao = -1
        elif esquerda:
            j.contador += 1
            j.sentido = "e"
            j.direcao = 1

        # Gravidade
        if j.pulo_aux == 0 and c.x % Q != 0:
            if em(c.y + Q, c.x) not in SOLIDOS and em(c.y + Q, c.x + Q) not in SOLIDOS:
                c.y += GRAVIDADE
                j.pulo = 0
            else:
                j.pulo = 1
                j.pulo_aux = 0
        elif j.pulo_aux == 0 and em(c.y + Q, c.x) not in SOLIDOS:
            c.y += GRAVIDADE
            j.pulo = 0
        else:
            j.pulo = 1
            j.pulo_aux = 0

        # Pulo
        vp = j.velocidade_pulo
        pulo_solto = rl.is_key_released(rl.KEY_SPACE) or rl.is_key_released(rl.KEY_W) or rl.is_key_released(rl.KEY_UP)
        pulo_segurado = rl.is_key_down(rl.KEY_SPACE) or rl.is_key_down(rl.KEY_W) or rl.is_key_down(rl.KEY_UP)
        if c.x % Q != 0:
            teto = em(c.y - vp, c.x) in SOLIDOS or em(c.y - vp, c.x + Q) in SOLIDOS
        else:
            teto = em(c.y - vp, c.x) in SOLIDOS
        if pulo_solto or j.pulo_max >= MAX_PULO or teto:  # Pulo encerrado
            j.pulo = 0
            j.pulo_max = 0
            j.pulo_aux = 0
        elif pulo_segurado and j.pulo == 1 and j.pulo_max <= MAX_PULO:
            c.y -= vp
            j.pulo_max += vp
            j.pulo_aux = 1  # Nao permite a gravidade continuar

        # Soco: quebra blocos e mata monstros na posicao ao lado do jogador
        if rl.is_key_pressed(rl.KEY_Z):
            rl.play_sound(self.som_socar)
            if j.sentido == "d":
                rl.draw_texture_rec(self.tex_soco, rl.Rectangle(0, 0, -Q, Q), rl.Vector2(c.x + Q, c.y), rl.WHITE)
                if not self.quebrar_bloco(c.y, c.x + Q) and c.x % Q != 0:
                    self.quebrar_bloco(c.y, c.x + 2 * Q)
                if c.y % Q != 0:
                    if not self.quebrar_bloco(c.y + Q, c.x + Q) and c.x % Q != 0:
                        self.quebrar_bloco(c.y + Q, c.x + 2 * Q)
                area = Retangulo(c.x + Q, c.y, Q, Q)
            elif j.sentido == "e":
                rl.draw_texture(self.tex_soco, c.x - Q, c.y, rl.WHITE)
                if not self.quebrar_bloco(c.y, c.x - Q) and c.x % Q != 0:
                    self.quebrar_bloco(c.y, c.x - 2 * Q)
                if c.y % Q != 0:
                    if not self.quebrar_bloco(c.y + Q, c.x - Q) and c.x % Q != 0:
                        self.quebrar_bloco(c.y + Q, c.x - 2 * Q)
                area = Retangulo(c.x - Q, c.y, Q, Q)
            else:  # 'b'
                rl.draw_texture_rec(self.tex_soco, rl.Rectangle(Q, 0, Q, Q), rl.Vector2(c.x, c.y + Q), rl.WHITE)
                if not self.quebrar_bloco(c.y + Q, c.x) and c.y % Q != 0:
                    self.quebrar_bloco(c.y + 2 * Q, c.x)
                if c.x % Q != 0:
                    if not self.quebrar_bloco(c.y + Q, c.x + Q) and c.y % Q != 0:
                        self.quebrar_bloco(c.y + 2 * Q, c.x + Q)
                area = Retangulo(c.x, c.y + Q, Q, Q)
            for m in self.monstros[:self.monstros_no_mapa]:
                if colide(area, m.corpo):
                    self.matar_monstro(m)

        # Superpoder: arremessa um objeto gastando coletaveis
        novo_arremesso = False
        if rl.is_key_pressed(rl.KEY_X):
            custo = COLETAVEIS_PARA_OBJETO * self.dificuldade
            if (j.modo_deus == 1 or j.coletaveis >= custo) and j.objetos_arremessados < MAX_OBJETOS:
                rl.play_sound(self.som_arremessar_objeto)
                j.objetos_arremessados += 1
                novo_arremesso = True
                if j.modo_deus == 0:
                    j.coletaveis -= custo
            else:
                rl.play_sound(self.som_falha_objeto)
        if j.objetos_arremessados > 0:
            for i in range(MAX_OBJETOS):
                if self.atualizar_objeto(i, novo_arremesso):
                    novo_arremesso = False  # O novo arremesso ocupa so o primeiro espaco livre

        # Espinhos
        if c.x % Q != 0 and c.y % Q != 0:
            espinho = em(c.y + Q, c.x + Q) == "X"
        elif c.y % Q != 0:
            espinho = em(c.y + Q, c.x) == "X"
        elif c.x % Q != 0:
            espinho = "X" in (em(c.y, c.x + Q), em(c.y + Q, c.x), em(c.y + Q, c.x + Q),
                              em(c.y - vp, c.x + Q), em(c.y - vp, c.x))
        else:
            espinho = (j.vida == 1 and em(c.y, c.x) == "X") or em(c.y + Q, c.x) == "X" or em(c.y - vp, c.x) == "X"
        if espinho:
            self.perder_vida()

        # Coletaveis (varios testes permitem pegar mais de um por vez)
        if c.x % Q != 0 and c.y % Q != 0:
            self.coletar(c.y + Q, c.x + Q)
        if c.y % Q != 0:
            self.coletar(c.y + Q, c.x)
        if c.x % Q != 0:
            self.coletar(c.y, c.x + Q)
        self.coletar(c.y, c.x)

        # Portal
        if colide(c, self.portal_pos):
            j.fase_atual += 1
            self.mapa_atual = f"mapa{j.fase_atual}.txt"
            j.vida -= 1  # Reinicia a partida no mapa seguinte
            j.vida_total += 1  # Bonus de 1 vida por mapa completo
            j.pontuacao += 250
            self.fim_desenho()
            rl.begin_drawing()
            rl.clear_background(rl.RAYWHITE)
            if j.reliquias == self.numero_de_mapas:  # Todas as reliquias: final bom
                rl.play_sound(self.som_fim_bom)
                rl.draw_texture(self.tex_final_bom, 0, 0, rl.WHITE)
                self.fim_desenho()
                rl.wait_time(6)
                self.voltar_ao_menu()
            elif j.fase_atual > self.numero_de_mapas:  # Passou do ultimo mapa sem todas: final ruim
                rl.play_sound(self.som_fim_ruim)
                rl.draw_texture(self.tex_final_ruim, 0, 0, rl.WHITE)
                self.fim_desenho()
                rl.wait_time(6)
                self.voltar_ao_menu()
            else:
                rl.draw_texture(self.tex_level_complete, 0, 0, rl.WHITE)
                self.fim_desenho()
                rl.play_sound(self.som_level_complete)
                rl.wait_time(3)
            self.fim_desenho()

        # Reliquia
        if colide(c, self.reliquia):
            j.reliquias += 1
            j.reliquia_fase_atual = 1
            j.pontuacao += 300
            j.pontuacao_fase_atual += 300
            self.reliquia.zera()
            rl.play_sound(self.som_coletar_reliquia)

        # Jogador: primeira linha de sprites para os lados, segunda olhando para baixo
        linha_sprite = Q if j.sentido == "b" else 0
        rl.draw_texture_rec(self.tex_jogador,
                            rl.Rectangle(Q * (j.contador // 5), linha_sprite, c.width * j.direcao, c.height),
                            rl.Vector2(c.x, c.y), rl.WHITE)

        if rl.is_key_pressed(rl.KEY_R):  # Reinicia o mapa
            j.vida -= 1
            j.pontuacao -= j.pontuacao_fase_atual + 100
            if j.reliquia_fase_atual == 1:
                j.reliquias -= 1
        if j.pontuacao < 0:
            j.pontuacao = 0

        self.desenhar_hud()
        self.tocar_musica(self.crumbling_castle)
        rl.clear_background(rl.WHITE)

        # Game over
        if j.vida_total <= 0 and j.modo_deus == 0:
            remover(self.saves.atual)
            rl.stop_music_stream(self.crumbling_castle)
            self.fim_desenho()
            rl.begin_drawing()
            rl.clear_background(rl.RAYWHITE)
            rl.draw_texture(self.tex_game_over, 0, 0, rl.WHITE)
            rl.play_sound(self.som_game_over1)
            rl.play_sound(self.som_game_over2)
            self.fim_desenho()
            rl.wait_time(3)
            self.voltar_ao_menu()
        self.fim_desenho()

        if rl.is_key_pressed(rl.KEY_ESCAPE):
            self.menu_pause()

    def atualizar_objeto(self, i, novo_arremesso):
        """Inicia (se for um novo arremesso), desenha, move e testa colisoes de um objeto arremessado.
        Retorna se o objeto foi iniciado agora."""
        j, Q, VO = self.jogador, QUADRADO, VELOCIDADE_OBJETO
        o, em = j.objetos[i], self.mapa.em
        iniciado = j.sentido_objetos[i] == "s" and novo_arremesso
        if iniciado:
            j.sentido_objetos[i] = j.sentido
            if j.sentido == "d":
                o.x, o.y = j.corpo.x + Q, j.corpo.y + Q // 4
            elif j.sentido == "e":
                o.x, o.y = j.corpo.x - Q // 2, j.corpo.y + Q // 4
            else:  # 'b'
                o.x, o.y = j.corpo.x + Q // 4, j.corpo.y + Q
            o.width = o.height = Q // 2
        if o.y == 0:  # Objeto inexistente
            return iniciado
        rl.draw_texture_rec(self.tex_objeto, rl.Rectangle(0, 0, o.width, o.height), rl.Vector2(o.x, o.y), rl.WHITE)
        sentido = j.sentido_objetos[i]
        if sentido == "d":
            o.x += VO
            pontos = ((o.y, o.x + VO), (o.y + Q // 2, o.x + VO))
        elif sentido == "e":
            o.x -= VO
            pontos = ((o.y, o.x), (o.y + Q // 2, o.x))
        elif sentido == "b":
            o.y += VO
            pontos = ((o.y + VO, o.x), (o.y + VO, o.x + Q // 2))
        else:
            return iniciado
        if self.quebrar_bloco(*pontos[0]) or self.quebrar_bloco(*pontos[1]):
            self.zera_objeto(i)
        elif em(*pontos[0]) in BARREIRAS_OBJETO or em(*pontos[1]) in BARREIRAS_OBJETO:
            self.zera_objeto(i)
        return iniciado

    def voltar_ao_menu(self):
        self.comeco = 0
        self.continuar_menu = 0
        self.opcao = 1

    def desenhar_hud(self):
        j, dif = self.jogador, self.dificuldade
        # HUD superior
        rl.draw_rectangle(0, 0, LARGURA, HUD, rl.BLUE)
        rl.draw_text(f"Fase: {j.fase_atual} / {self.numero_de_mapas}", LARGURA // 128, HUD // 4, 50, rl.BLACK)
        rl.draw_text(NOME_DO_JOGO, LARGURA * 17 // 64, HUD // 4, 40, rl.RED)
        rl.draw_text("Dificuldade: Facil" if dif == 1 else "Dificuldade: Dificil", LARGURA * 5 // 8, HUD // 4, 50, rl.BLACK)
        # HUD inferior
        y = ALTURA - HUD // 2
        rl.draw_rectangle(0, ALTURA - HUD, LARGURA, HUD, rl.BLUE)
        rl.draw_texture(self.tex_coletavel, LARGURA // 128, y, rl.WHITE)
        rl.draw_text(f"Coletaveis: {j.coletaveis}", LARGURA // 32, y, 25, rl.BLACK)
        rl.draw_texture(self.tex_reliquia, LARGURA * 12 // 64, y, rl.WHITE)
        rl.draw_text(f"Reliquias: {j.reliquias} / {self.numero_de_mapas}", LARGURA * 14 // 64, y, 25, rl.BLACK)
        rl.draw_texture(self.tex_vida, LARGURA * 53 // 128, y, rl.WHITE)
        if j.modo_deus == 1:  # Vida infinita
            vidas = "Vidas: 999"
        elif dif == 1:
            vidas = f"Vidas: {j.vida_total}"
        else:  # No dificil qualquer colisao e game over
            vidas = "Vidas: 1"
        rl.draw_text(vidas, LARGURA * 28 // 64, y, 25, rl.BLACK)
        rl.draw_texture(self.tex_objeto, LARGURA * 141 // 256, y + 5, rl.WHITE)
        custo = COLETAVEIS_PARA_OBJETO * dif
        if j.coletaveis < custo:
            disponiveis = 0
        elif j.coletaveis < custo * 2:
            disponiveis = 1 - j.objetos_arremessados
        elif j.coletaveis < custo * 3:
            disponiveis = 2 - j.objetos_arremessados
        else:
            disponiveis = 3 - j.objetos_arremessados
        rl.draw_text(f"Objetos Disponiveis: {disponiveis}", LARGURA * 72 // 128, y, 25, rl.BLACK)
        rl.draw_texture(self.tex_pontos, LARGURA * 101 // 128, y, rl.WHITE)
        rl.draw_text(f"Pontos: {j.pontuacao}", LARGURA * 13 // 16, y, 25, rl.BLACK)

    def menu_pause(self):
        j = self.jogador
        self.fim_desenho()
        opcao_pause = 1
        pause = 1
        while pause == 1:
            rl.begin_drawing()
            self.tocar_musica(self.intrasport)
            rl.clear_background(rl.BLACK)
            for y in Y_MENU:
                rl.draw_rectangle(LARGURA // 8, y, LARGURA * 6 // 8, ALTURA // 12, rl.BLUE)
            rl.draw_rectangle(LARGURA // 8, Y_MENU[opcao_pause - 1], LARGURA * 6 // 8, ALTURA // 12, rl.DARKBLUE)
            if rl.is_key_pressed(rl.KEY_ENTER):
                if opcao_pause == 1:  # Continuar Jogo
                    rl.play_sound(self.som_selecionar)
                    pause = 0
                elif opcao_pause == 2:  # Salvar Jogo
                    rl.play_sound(self.som_selecionar)
                    self.salvar_jogo()
                elif opcao_pause == 3:  # Config
                    rl.play_sound(self.som_selecionar)
                    rl.play_sound(self.som_config)
                    self.config()
                elif opcao_pause == 4:  # Skins (nao implementado na versao original)
                    rl.play_sound(self.som_selecionar)
                    rl.play_sound(self.som_skins)
                elif opcao_pause == 5:  # Menu Principal
                    rl.play_sound(self.som_selecionar)
                    pause = 0
                    j.vida = 0
                    self.voltar_ao_menu()
                elif opcao_pause == 6:  # Sair Do Jogo
                    rl.play_sound(self.som_sair)
                    rl.play_sound(self.som_selecionar)
                    pause = 0
                    j.vida = 0
                    self.comeco = 0
                    self.continuar_menu = 0
                    rl.wait_time(2)  # Tempo para a mensagem de despedida ser tocada
                    self.fechar = 1
            for texto, y in zip(("Continuar Jogo", "Salvar", "Config", "Skins", "Menu Principal", "Sair Do Jogo"), Y_MENU):
                self.texto_centralizado(texto, y, 60, rl.WHITE)
            if rl.is_key_pressed(rl.KEY_ESCAPE):  # ESC tambem volta ao jogo
                pause = 0
            opcao_pause = self.selecionador_menus(opcao_pause, 6)
            self.fim_desenho()


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))  # Assets, mapas e saves sao relativos ao jogo
    Jogo().executar()
