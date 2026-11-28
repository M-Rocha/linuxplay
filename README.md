# LinuxCine Brasil

Aplicativo de desktop para Linux para assistir **TV ao vivo**, explorar **filmes e séries** e organizar **nuvens** de conteúdo adicionadas pelo usuário, em uma interface nativa feita com **Python + PySide6 (Qt6/FFmpeg)**.

> **Aviso importante:** o LinuxCine **não fornece conteúdo**. Ele é um player/organizador que reproduz listas e fontes adicionadas pelo próprio usuário.

## Status do projeto

Este projeto **está funcional**, mas ainda precisa de melhorias.

Atualmente:
- ✅ Abre **canais de TV ao vivo**.
- ✅ Abre **alguns filmes em on-demand** (quando a fonte/lista adicionada contém URL de mídia reproduzível).
- ✅ Possui aba de **Nuvens** e catálogo/metadados para organização.
- ⚠️ O catálogo de filmes/séries ainda **precisa de mais links/fontes para abrir os títulos**. Hoje existe catálogo, mas nem todo item tem stream associado.
- ⚠️ A **integração de nuvens no estilo UniCine** ainda precisa evoluir.

## Ajuda da comunidade / contribuições

Este projeto foi **criado com ajuda de IA** e está aberto para colaboração.

Se você quiser contribuir, toda ajuda é bem-vinda — especialmente para:

- Melhorar a **integração de nuvens** no estilo UniCine;
- Resolver a associação entre **catálogo e links reproduzíveis** de filmes/séries;
- Melhorar suporte a formatos/fontes de nuvem;
- Corrigir bugs, melhorar UX e documentação.

Para contribuir:
1. Faça um fork do repositório.
2. Crie uma branch: `git checkout -b minha-melhoria`.
3. Faça suas alterações e commit.
4. Abra um Pull Request descrevendo claramente o problema/solução.

## Recursos

- Player nativo para Linux (Wayland/X11).
- TV ao vivo com listas públicas/comunitárias configuráveis.
- Suporte a listas personalizadas `.m3u` / `.m3u8`.
- Aba **☁ Nuvens** para cadastrar e gerenciar fontes de filmes/séries.
- Busca de títulos dentro das nuvens.
- Catálogo embutido (`unicine_catalog.json`) com metadados de títulos.
- Associação automática de streams quando uma playlist adicionada contém títulos compatíveis.
- Histórico, favoritos, cache de miniaturas/metadados e configurações locais.

## Formatos aceitos nas nuvens

- M3U / M3U8 (incluindo `#EXTINF` e `group-title`)
- JSON (lista direta, `{items:[...]}`, `{filmes:[...]}`, `{series:[...]}`, etc.)
- TXT / CSV (`Nome, URL`, `Nome | URL`, `Nome; URL` ou uma URL por linha)
- ZIP contendo qualquer um dos formatos acima
- Arquivo local com caminho absoluto

## Instalação

### Requisitos

- Linux
- Python 3
- FFmpeg / bibliotecas multimídia do sistema (para reprodução via Qt/FFmpeg)
- Dependência Python: `PySide6>=6.6.0`

### Instalação rápida

```bash
git clone <URL_DO_SEU_REPOSITORIO>
cd linuxplay
chmod +x instalar_e_rodar.sh LinuxCine LinuxCine.sh
./instalar_e_rodar.sh
```

O script:
- cria um ambiente virtual `venv/` (se necessário);
- instala/atualiza `PySide6`;
- cria atalho no menu de aplicativos;
- inicia o LinuxCine.

### Ubuntu / Debian / Mint

Se a criação do `venv` falhar:

```bash
sudo apt update && sudo apt install -y python3-venv
```

### Execução manual

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 linuxcine.py
```

Ou use os lançadores:

```bash
./LinuxCine
# ou
./LinuxCine.sh
```

## Como usar

1. Abra o LinuxCine.
2. Use as abas/listas para navegar por canais e conteúdos.
3. Clique no botão **☁** ou abra a aba **☁ NUVENS** para adicionar suas fontes.
4. Adicione playlists/fontes com URLs de mídia para reproduzir títulos.

### Exemplo de M3U

```m3u
#EXTM3U
#EXTINF:-1 group-title="Filmes",Meu Filme 2026
https://SEU-SERVIDOR/filme.mp4
```

## Atalhos

- **Clique simples** em canal/filme: abre na janela menor lateral
- **Duplo clique** no vídeo/item: abre em Tela Cheia
- **F**: alterna Tela Cheia
- **ESC**: sai da Tela Cheia
- **PageUp / PageDown**: troca de canal (zapping)
- **R**: reconecta o sinal
- **M**: mudo
- **⛛ / 👤**: adicionar listas `.m3u` / `.m3u8`
- **☁**: gerenciar nuvens de filmes e séries

## Estrutura do projeto

```text
.
├── linuxcine.py              # Aplicação principal (Python + PySide6)
├── instalar_e_rodar.sh       # Instala dependências e executa
├── LinuxCine                 # Lançador
├── LinuxCine.sh              # Lançador alternativo
├── clouds.json               # Nuvens cadastradas
├── unicine_catalog.json      # Catálogo embutido (metadados)
├── config.json               # Configurações padrão
├── requirements.txt          # Dependências Python
├── linuxcine.svg             # Ícone
└── LEIA-ME.txt               # Notas do pacote
```

## Observações sobre nuvem/catálogo

- O arquivo `unicine_catalog.json` contém **metadados** (sem credenciais/tokens/URLs de stream).
- Ao abrir um título do catálogo sem stream associado, o app pode informar que a mídia não está disponível.
- Para reproduzir, adicione uma nuvem/playlist com URLs reais de mídia.

## Licença

Defina a licença do projeto antes da publicação pública (por exemplo, MIT, GPL-3.0, etc.), conforme sua preferência.
