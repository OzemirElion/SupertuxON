# SupertuxON — Arquitetura e mapa de impacto do multiplayer local

**Revisão:** 0.1 — 23/12/2026  
**Status:** análise estática inicial; não validada em execução.  
**Upstream:** [SuperTux/supertux](https://github.com/SuperTux/supertux)  
**Base auditada:** [`01113f60a5935d922714a4b76c1dae11f1608873`](https://github.com/SuperTux/supertux/commit/01113f60a5935d922714a4b76c1dae11f1608873) (master, versão do projeto 0.7.0).  
**Branch de trabalho:** `feature/local-coop`. O master do fork permanece como referência upstream.

## 1. Objetivo e limites da auditoria

Evoluir o multiplayer local nativo, inicialmente para dois jogadores na mesma tela, preservando o modo individual, os níveis originais do SuperTux e a capacidade técnica de expansão futura. Não há necessidade de criar uma engine de rede, câmera dividida ou novos personagens para o protótipo. A funcionalidade multiplayer já consta no NEWS.md da versão 0.7.0.

Foram consultados os arquivos centrais do jogo, build, entrada, câmera, jogador, setores, sessão, menus, status, save, colisão e amostras de objetos. A busca de referências complementa a leitura, mas não é uma auditoria exaustiva de todos os arquivos. A clonagem integral falhou por certificado TLS no ambiente de análise. Nenhum binário foi compilado ou executado. Não confundir comportamento inferido do código com resultado de teste.

## 2. Tecnologia

| Camada | Implementação |
|---|---|
| Linguagem | C++17 (CMake exige 3.22 ou superior) |
| Eventos e dispositivos | SDL3, gamepads e joysticks; associações independentes por jogador |
| Renderização | SDL3 ou OpenGL conforme opções de build; sprites e transformações da câmera |
| Áudio | OpenAL, Ogg/Vorbis |
| Dados | PhysFS e arquivos S-expression; recursos em data/ |
| Scripts | Squirrel via simplesquirrel |
| Build | CMake, submódulos Git; testes opcionais GoogleTest |

Consultar [INSTALL.md](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/INSTALL.md), [CMakeLists.txt](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/CMakeLists.txt), [.gitmodules](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/.gitmodules) e [BuildTests.cmake](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/mk/cmake/SuperTux/BuildTests.cmake).

## 3. Mapa funcional

```mermaid
flowchart TD
  SDL[Eventos SDL3] --> Input[InputManager]
  Input --> Keyboard[KeyboardManager / KeyboardConfig]
  Input --> Pad[GameControllerManager / JoystickManager]
  Keyboard --> Controllers[Controller por ID]
  Pad --> Controllers
  Session[GameSession] --> Level[Level]
  Level --> Sector[Sector ativo]
  Sector --> P1[Player 0]
  Sector --> P2[Player 1]
  Controllers --> P1
  Controllers --> P2
  P1 --> Status[PlayerStatus]
  P2 --> Status
  Status --> HUD[PlayerStatusHUD]
  Status --> Save[Savegame]
  Sector --> Camera[Camera compartilhada]
  Sector --> Collision[CollisionSystem]
  Sector --> Objects[Objetos, triggers, inimigos]
  Camera --> Render[DrawingContext / renderização]
```

O diagrama representa dependências lógicas, não um grafo exaustivo de ownership. A sessão coordena o nível e suas transições. Os jogadores são objetos do setor; Level disponibiliza os jogadores e Sector::activate transfere os jogadores ao setor ativo. InputManager possui controladores indexados; cada Player recebe um controlador pelo ID. PlayerStatus contém o estado compartilhado da equipe e vetores individuais.

## 4. Referências auditadas e comportamento atual

Todos os caminhos a seguir são relativos à raiz. Links fixam o commit de base; números de linha poderão mudar na branch.

| Subsistema | Arquivo / pontos de interesse | Comportamento verificado por leitura |
|---|---|---|
| Entrada | [src/control/input_manager.cpp:28–61](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/src/control/input_manager.cpp#L28-L61), :93–175 | Um Controller inicial; limite padrão 4; override multiplayer_no_limit; despacho por SDL; push/pop de usuários. |
| Dispositivos | src/control/game_controller_manager.cpp, joystick_manager.cpp, keyboard_manager.cpp, keyboard_config.hpp | Associação por ID, autogerenciamento, multibind opcional e mapeamento de teclas para jogador/ação. |
| UI | src/supertux/menu/multiplayer_menu.cpp, multiplayer_players_menu.cpp, multiplayer_player_menu.cpp, options_menu.cpp | Gerenciar usuários e dispositivos, adicionar teclado/gamepad, forçar spawn/respawn/remove quando aplicável. |
| Inicialização | [src/supertux/level.cpp:75–114](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/src/supertux/level.cpp#L75-L114) | Cria Player 0 e demais usuários elegíveis; HUD e jogadores são adicionados aos setores. |
| Sessão | [src/supertux/game_session.cpp:159–198](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/src/supertux/game_session.cpp#L159-L198), :504–522, :923+ | Adição/remoção em sessão, reinício em derrota coletiva, sequências de conclusão coordenadas por sessão. |
| Setor | [src/supertux/sector.cpp:220–270](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/src/supertux/sector.cpp#L220-L270), :693–720 | Move todos para o setor ativo; spawn coletivo com deslocamento paliativo; encontra jogador vivo mais próximo. |
| Jogador | src/object/player.hpp, [src/object/player.cpp:160–165](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/src/object/player.cpp#L160-L165), :429–456, :2467–2504, :2600–2618, :3093–3135 | Player contém ID, controlador, física, habilidades, indicador numérico temporário, colisões e mecanismos de retorno. |
| Câmera | [src/object/camera.cpp:348–368](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/src/object/camera.cpp#L348-L368), [598–668](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/src/object/camera.cpp#L598-L668) | Modo NORMAL escolhe algoritmo multiplayer quando existem múltiplos Players no setor. Usa bounding boxes dos vivos, margens, look/peek, escala e suavização; modos de script/autoscroll são tratados separadamente. |
| Física | src/collision/collision_system.cpp; src/object/player.cpp:2467–2504 e :2659–2689 | Sistema por grupos de colisão; Player reconhece outro Player e retorna ABORT_MOVE; limites atuais de Player::check_bounds referem-se ao setor, não a uma política de separação cooperativa. |
| Estado | src/supertux/player_status.hpp e .cpp | m_num_players e vetores bonus/m_item_pockets por ID; moedas e tuxdolls compartilhados; leitura/escrita com num_players. |
| HUD | [src/supertux/player_status_hud.cpp:122–154](https://github.com/SuperTux/supertux/blob/01113f60a5935d922714a4b76c1dae11f1608873/src/supertux/player_status_hud.cpp#L122-L154) | Bolsos exibidos em loop por usuários de InputManager; exige coerência com m_item_pockets. |
| Save | src/supertux/savegame.cpp | PlayerStatus inicializado a partir do número de usuários e serializado com o save. |
| Objetos | src/trigger/door.cpp, sequence_trigger.cpp; src/object/firefly.cpp, coin.cpp, powerup.cpp, bonus_block.cpp, bullet.cpp, level_time.cpp | Portas e sequências conhecem jogador acionador; checkpoint compartilhado; power-up atribuído ao jogador em colisão; munição tem proprietário; tempo de fase coletivo. |
| IA | src/badguy/badguy.cpp e src/supertux/sector.cpp | get_nearest_player seleciona jogador vivo; muitos inimigos já usam essa abstração, sem garantia de compatibilidade de todos. |
| Mapa-múndi | src/worldmap/worldmap.cpp, src/supertux/savegame.cpp | Tratar como camada de navegação/progressão distinta da partida; validar mudança de número de jogadores fora do setor de fase. |

## 5. Fluxos de interesse

### Entrada e saída
1. InputManager registra controladores lógicos.
2. O menu pode adicionar usuário, associar teclado ou gamepad. Gerenciadores de dispositivos também tratam conexão/desconexão.
3. GameSession::on_player_added cria a instância e chama multiplayer_prepare_spawn.
4. O jogador aguarda alvo válido e pressiona ACTION para nascer. Remoção precisa respeitar o tempo de vida de Player, Controller, vetores de status e callbacks.

### Morte
- Player perde bonus em determinadas condições; morte desabilita colisão.
- Se houver companheiro ativo, o jogador pode voltar via multiplayer_respawn; busca o alvo por UID e atualmente posiciona-se na posição dele.
- Sem jogadores vivos, a sessão coordena reinício/checkpoint conforme regras existentes.

### Câmera
- Calcula retângulo dos jogadores vivos + margens e limita o fator de escala em relação ao setor e à escala de script.
- Usa suavização por peso de 0,1. Não assumir que isso já oferece limite confortável de separação ou qualidade em todas as proporções de tela.
- Respeitar NORMAL, AUTOSCROLL, MANUAL, FREE, SCROLLTO; não substituir a câmera de scripts globalmente.

## 6. Auditoria de risco priorizada

| ID | Risco | Evidência | Prioridade |
|---|---|---|---|
| A1 | Estado de jogador e controlador divergem, HUD acessa vetor fora dos limites | Loop de InputManager no HUD vs. tamanho de PlayerStatus; [#3808](https://github.com/SuperTux/supertux/issues/3808) | P0 |
| A2 | Crash em menu ou conexão de controle | [#3914](https://github.com/SuperTux/supertux/issues/3914); gestão automática de dispositivos | P0 |
| A3 | Gamepad sem mapeamento não participa | [#3854](https://github.com/SuperTux/supertux/issues/3854) | P1 |
| A4 | Spawn sobreposto/inseguro, transição de porta ou checkpoint | Sector::activate contém workaround explícito; multiplayer_respawn usa posição do alvo | P1 |
| A5 | Zoom excessivamente afastado, tremor, jogador perdido em autoscroll | Camera::update_scroll_normal_multiplayer, Player::check_bounds | P1 |
| A6 | Dependências do primeiro jogador | Busca de get_players()[0] identificou nove arquivos: flip_level_transformer, level_time, brick, supertux_api, coin, title_screen, game_menu, camera, game_session | P1 |
| A7 | Scripts de fase e chefe assumem Tux único | supertux_api.cpp tem chamadas legadas indexadas em 0; examinar scripts em data/ | P1 |
| A8 | Conclusão/derrota simultânea e transições | GameSession::start_sequence e update; portas; firefly; temporizador | P1 |
| A9 | Bloqueio mútuo ou efeitos de tiro/itens duplicados | Player::collision, bullet, bonus_block, coin, powerup | P2 |

As issues são relatos upstream, não comprovação de que o SupertuxON reproduz a falha. Nem todo acesso a player 0 é erro: título, estado compartilhado e lógica legada podem ser intencionais. Auditar caso a caso; não fazer substituição global.

## 7. Princípios de arquitetura para mudanças

- Manter a lógica singleton de partida/câmera e múltiplas entidades Player; não duplicar a engine.
- Preservar capacidade genérica de múltiplos jogadores. Limitar o modo inicial na política de sessão, sem hardcode espalhado.
- Um ID estável por jogador ativo; não confundir ID, índice de vetor, dispositivo e UID de objeto.
- Garantir ordem de criação/remoção de controlador, status, entidade e HUD. Validar invariantes antes de acessar vetores.
- Manter os estados compartilhados de equipe separados dos individuais. Não mudar formato de save inadvertidamente.
- Compatibilidade solo: quaisquer regras novas de cooperação condicionadas ao modo/participação.
- Nenhuma alteração de física, câmera ou conteúdo de fase sem teste reproduzível.
- Preservar licença e atribuições do upstream. Novas mecânicas e elementos visuais devem ser próprios/licenciados.

## 8. Auditoria integral pendente

A próxima etapa é clonar o fork com submódulos em uma máquina com acesso Git funcional; estabelecer o baseline de build/teste; inventariar `src/`, `tests/`, scripts e formatos de dados; mapear referências a Player/Tux e pressupostos de singleton; executar casos com dois jogadores e registrar resultados e regressões. Só depois iniciar mudanças de gameplay. A especificação associada define critérios de aceite e escopo. 
