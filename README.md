# 🎵 YouTube Downloader

Uma ferramenta CLI **profissional** e **robusta** para baixar vídeos e playlists do YouTube em múltiplos formatos de áudio de alta qualidade (MP3, M4A, OGG, WAV), com recursos avançados de retry, downloads paralelos, auto-updater e muito mais.

![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)

## 🏆 Diferenciais

**Por que escolher este downloader?**

| Recurso | Outros Tools | **yt-download** |
|---------|--------------|---------------------|
| 📊 **Progresso** | "Baixando..." | ⚡ Velocidade + ETA + % |
| 🔄 **Falhas** | Erro = fim | 🛡️ 3 tentativas automáticas |
| ⚡ **Playlists** | Sequencial apenas | 🚀 Downloads paralelos |
| 📦 **Tamanho** | Estimativa/0MB | 📏 Cálculo real do arquivo |
| 🔧 **Config** | Arquivo manual | 🎛️ Interface interativa |
| 🔍 **Debug** | Sem logs | 📝 Sistema completo |
| 🔄 **Updates** | Manual | 🤖 Auto-updater GitHub |
| 🛡️ **Sistema** | Sem verificação | ✅ Testes FFmpeg + YouTube |

## ✨ Características

### 🎯 **Core Features**
- **🚀 Interface CLI intuitiva** com menus interativos coloridos
- **📱 Detecção automática** de vídeos únicos vs playlists
- **⚙️ Dois modos de operação**: Automático (rápido) e Manual (personalizável)
- **🎧 Múltiplos formatos**: MP3, M4A, OGG, WAV com qualidades configuráveis
- **📊 Histórico completo** com estatísticas detalhadas de downloads
- **⚡ Baseado em yt-dlp** (mais rápido e confiável que youtube-dl)

### 🔧 **Advanced Features**
- **📈 Progresso avançado** com velocidade, ETA e percentual em tempo real
- **🔄 Retry automático** com backoff exponencial (até 3 tentativas)
- **⚡ Downloads paralelos** para playlists (configurável)
- **🛡️ Validação robusta** de URLs com limpeza automática
- **🔍 Verificação de sistema** (FFmpeg + conectividade YouTube)
- **⚙️ Sistema de configuração** interativo completo

### 💎 **Professional Features**
- **🖼️ Download de thumbnails** dos vídeos (opcional)
- **📝 Sistema de logs** estruturado para debug
- **🔄 Auto-updater** integrado via GitHub
- **📁 Tratamento inteligente** de arquivos duplicados
- **🏷️ Sanitização automática** de nomes de arquivos
- **📊 Cálculo preciso** de tamanhos de arquivos

## 🛠️ Instalação

### Pré-requisitos

- Python 3.10 ou superior
- FFmpeg instalado no sistema

### 1. Instale o FFmpeg

#### macOS (Homebrew)

```bash
brew install ffmpeg
```

#### Ubuntu/Debian

```bash
sudo apt update && sudo apt install ffmpeg
```

#### Windows

- Baixe de [ffmpeg.org](https://ffmpeg.org/download.html)
- Adicione ao PATH do sistema

### 2. Instale o yt-download

#### macOS e Linux

```bash
python3 -m pip install --user git+https://github.com/0livrdavid/yt-download.git
```

#### Windows

```bat
py -m pip install --user git+https://github.com/0livrdavid/yt-download.git
```

Isso instala o comando `yt-download` no usuário atual, sem precisar de `sudo` ou permissões de administrador.

### 3. Se `yt-download` não for encontrado, ajuste o PATH

Na maioria dos casos o comando já funciona logo após a instalação. Se o terminal disser que `yt-download` não existe, adicione a pasta de scripts do Python ao `PATH`.

#### macOS e Linux

Para a sessão atual:

```bash
export PATH="$(python3 -m site --user-base)/bin:$PATH"
```

Para manter em novas sessões:

```bash
echo 'export PATH="$(python3 -m site --user-base)/bin:$PATH"' >> ~/.zprofile
source ~/.zprofile
```

#### Windows

Adicione ao `PATH` a pasta `Scripts` da sua instalação de Python do usuário. Ela costuma ser algo como:

```text
C:\Users\SEU_USUARIO\AppData\Roaming\Python\Python39\Scripts
```

ou:

```text
C:\Users\SEU_USUARIO\AppData\Roaming\Python\Python311\Scripts
```

O número da versão pode mudar conforme o Python instalado.

### 4. Teste a instalação

Depois disso, o comando já deve estar funcionando:

```bash
yt-download --version
```

Se quiser abrir direto o programa:

```bash
yt-download
```

### Instalação local para desenvolvimento

Se você já clonou este repositório e quer instalar a versão local do projeto:

```bash
python3 -m pip install --user .
```

No Windows:

```bat
py -m pip install --user .
```

### Compatibilidade com instalações antigas

Versões antigas do projeto salvavam arquivos como `~/yt_download_config.json`,
`~/yt_download_history.json` e `~/yt_download.log` diretamente na sua pasta pessoal.

A versão atual continua lendo esses arquivos antigos automaticamente. Se eles já
existirem, serão reaproveitados sem você precisar mover nada manualmente.

> 💡 **Dica**: Para desinstalar completamente, veja a seção [🗑️ Desinstalação](#️-desinstalação)

## 🚀 Como Usar

### ⚡ Início Rápido - Downloads Ultra-Rápidos

**Para playlists 3x mais rápidas, configure primeiro:**

```bash
# 1. Configure uma vez (recomendado)
yt-download --config
# Ative "Downloads Paralelos" = Sim

# 2. Use normalmente
yt-download
```

### Modo Interativo (Recomendado)

```bash
yt-download
```

O programa irá:
1. **Mostrar sua configuração atual** (formato, qualidade, download paralelo)
2. Solicitar o link do YouTube
3. Detectar automaticamente se é vídeo ou playlist
4. Perguntar o modo desejado (Automático ou Manual)
5. No modo manual, permitir escolher formato e qualidade
6. Realizar o download na pasta atual

Na tela do link, digite `/` para abrir os comandos. Continue digitando para filtrar, use ↑/↓ para navegar, Enter para escolher e Esc para voltar. Por exemplo, `/sys` seguido de Enter abre o diagnóstico.

| Comando | Ação |
|---------|------|
| `/config` | Editar configurações |
| `/history` | Consultar downloads |
| `/stats` | Ver estatísticas |
| `/moises` | Gerenciar a conta e a importação para o Moises Play |
| `/system` | Verificar o sistema e gerenciar atualizações |
| `/clear` | Limpar o histórico após confirmação |
| `/quit` | Sair |

Os atalhos anteriores continuam disponíveis ao digitar `/help`, `/check`, `/update`, `/update-engine`, `/reset` e `/exit`. Também é possível abrir os novos painéis com `yt-download --system` e `yt-download --moises`. O argumento `--clear` equivale a `--reset`.

### Linha de Comando Direta

```bash
# Download automático (MP3, melhor qualidade)
yt-download --url "https://youtube.com/watch?v=..." --auto

# Download com formato específico
yt-download --url "..." --format mp3 --quality 192

# Ver histórico com tamanhos reais
yt-download --history

# Ver estatísticas detalhadas
yt-download --stats

# Verificar se sistema está pronto (FFmpeg + YouTube)
yt-download --check

# Configurar aplicação interativamente
yt-download --config

# Verificar atualizações e instalar
yt-download --update

# Limpar histórico de downloads
yt-download --reset
```

## 📋 Exemplos de Uso

### Vídeo Único - Modo Automático
```bash
yt-download --url "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --auto
```

### Playlist Completa - Modo Manual
```bash
yt-download
# Cole: https://www.youtube.com/playlist?list=...
# Escolha: 2 (Manual)
# Formato: 1 (MP3)
# Qualidade: 1 (320 kbps)
```

### Verificar Histórico
```bash
yt-download --history
```

## 📁 Estrutura dos Arquivos

```
pasta-atual/
├── musica-individual.mp3
├── Playlist Name/
│   ├── 01 - Primeira Música.mp3
│   ├── 02 - Segunda Música.mp3
│   └── ...
```

Arquivos de configuração e histórico:

```text
~/.yt-download/yt_download_config.json
~/.yt-download/yt_download_history.json
~/.yt-download/yt_download.log
```

Compatibilidade legada:

```text
~/yt_download_config.json
~/yt_download_history.json
~/yt_download.log
```

## ⚙️ Configuração

### Interface Interativa
Use `yt-download --config` para configurar via interface gráfica interativa.

### 🎧 Moises Play

Ao concluir um download, escolha **Importar**, **Importar sempre**, **Agora não** (Enter) ou **Não perguntar mais**. Uma playlist recebe uma só pergunta. O envio inclui os arquivos novos concluídos com sucesso, um por vez na mesma sessão. A opção **Importar sempre** vale para músicas e playlists e fica salva após a confirmação do lote inteiro.

Use `/moises` para verificar a conta, conectar, trocar de conta ou desconectar o perfil dedicado. O painel consulta a sessão em segundo plano quando o ambiente já existe. Trocar ou desconectar exige confirmação. A preferência de importação vale para músicas e playlists e é independente do login.

Você também pode mudar a preferência em `/config` ou `yt-download --config`. Selecione **Moises Play** e use ←/→ para escolher **Perguntar**, **Importar sempre** ou **Desativado**. Desativar mantém o login salvo.

Ao conectar ou importar pela primeira vez, o programa pede autorização para instalar o Playwright em `~/.yt-download/moises/venv`. Ele usa o Chrome instalado ou oferece instalar o Chromium em uma pasta exclusiva. Faça login no Moises quando a janela abrir. O navegador reutiliza o perfil dedicado em segundo plano enquanto a sessão for válida. Mantenha o perfil privado, pois ele contém dados de autenticação.

O áudio é enviado à sua biblioteca do Moises Play. A escolha dos instrumentos fica para você. Se a confirmação falhar, confira a biblioteca antes de repetir o envio das faixas pendentes. O arquivo local continua disponível. Sem terminal interativo, o programa só tenta importar no modo automático com ambiente e login já preparados.

### Arquivo de Configuração
O arquivo `~/.yt-download/yt_download_config.json` é criado automaticamente com:

```json
{
  "audio_format": "mp3",
  "audio_quality": "320",
  "moises_play": "ask",
  "download_thumbnails": false,
  "create_playlist_folder": true,
  "auto_mode_quality": "best",
  "history_enabled": true,
  "max_retries": 3,
  "duplicate_action": "skip",
  "parallel_downloads": false,
  "max_parallel_downloads": 3,
  "log_level": "INFO"
}
```

### Opções Disponíveis

| Configuração | Valores | Descrição |
|--------------|---------|-----------|
| `audio_format` | mp3, m4a, ogg, wav | Formato de áudio padrão |
| `audio_quality` | 128, 192, 256, 320 | Qualidade para MP3 (kbps) |
| `moises_play` | ask, always, off | Perguntar, importar sempre ou desativar a integração |
| `download_thumbnails` | true/false | 🖼️ Embute thumbnail como capa do áudio (MP3/M4A) |
| `duplicate_action` | skip, overwrite, rename | Ação para arquivos duplicados |
| **`parallel_downloads`** | **true/false** | **🚀 Downloads simultâneos em playlists** |
| `max_parallel_downloads` | 1-5 | Número máximo de downloads simultâneos |
| `max_retries` | 1-10 | Tentativas em caso de falha |
| `log_level` | DEBUG, INFO, WARNING, ERROR | Nível de logging |

### 🚀 Download Paralelo (Recomendado)

Para **acelerar significativamente** o download de playlists, ative o download paralelo:

```bash
# Edite o arquivo yt_download_config.json e altere:
"parallel_downloads": true,
"max_parallel_downloads": 3

# Ou use a interface interativa:
yt-download --config
```

**Performance com Download Paralelo:**
- ✅ **Playlist com 10 músicas**: ~2-3 minutos (vs 8-10 minutos sequencial)
- ✅ **Múltiplos downloads simultâneos**: Até 3x mais rápido
- ✅ **Uso otimizado da banda**: Aproveita melhor sua conexão

### 💡 Dicas de Performance

1. **Ative o Download Paralelo**: Para playlists, é a diferença entre 3 minutos e 10 minutos
2. **Use 3 downloads simultâneos**: Configuração ideal para a maioria das conexões
3. **Evite mais de 5 simultâneos**: Pode sobrecarregar o YouTube e sua conexão
4. **Monitore no modo verboso**: Use `--verbose` para ver o progresso detalhado

```bash
# Configuração otimizada recomendada:
{
  "parallel_downloads": true,
  "max_parallel_downloads": 3,
  "max_retries": 3
}
```

## 📊 Recursos do Histórico

### Informações Detalhadas
- **📅 Data e hora** de cada download
- **🎵 Título** completo do vídeo/música
- **⏱️ Duração** em minutos precisos
- **📦 Tamanho real** do arquivo em MB
- **🎧 Formato e qualidade** utilizados
- **🔗 URL original** do vídeo

### Estatísticas Avançadas
- **📈 Total de downloads** realizados
- **💾 Espaço ocupado** total em MB
- **⏰ Tempo total** de conteúdo baixado
- **📊 Tamanho médio** dos arquivos
- **📅 Data do último** download

### Comandos de Histórico
```bash
# Ver últimos 10 downloads com detalhes
yt-download --history

# Ver estatísticas completas
yt-download --stats

# Limpar todo o histórico
yt-download --reset
```

## 🔧 Formatos Suportados

| Formato | Qualidades Disponíveis | Recomendado Para |
|---------|------------------------|------------------|
| **MP3** | 128k, 192k, 256k, 320k | Uso geral, compatibilidade |
| **M4A** | Best, Worst | Qualidade superior, dispositivos Apple |
| **OGG** | Best, Worst | Código aberto, menor tamanho |
| **WAV** | Best, Worst | Áudio sem perda, edição |

## 🔧 Recursos Avançados

### Sistema e atualizações

No modo interativo, a tela inicial avisa quando há uma nova versão do aplicativo ou do motor yt-dlp. As consultas ocorrem em segundo plano. O programa guarda os resultados por 24 horas e repete consultas que falharam após uma hora.

Abra `/system` para verificar as versões, o EJS, o Node.js ou Deno, o FFmpeg, o acesso à página inicial do YouTube e a integração opcional com o Moises. **Verificar novamente** ignora o cache. O painel oferece apenas as atualizações aplicáveis e permite instalar ambas com **Atualizar tudo**. Confirme antes de instalar e reabra o programa após a atualização.

### Sistema de Verificação
```bash
# Verificar se tudo está funcionando
yt-download --check
```
- ✅ Valida instalação do FFmpeg
- ✅ Testa conectividade com YouTube
- ✅ Mostra latência dos servidores
- ✅ Verifica acesso a vídeos

### Atualização do aplicativo
```bash
yt-download --update
```
No modo interativo, digite `/update`. Confirme a instalação, encerre o aplicativo e execute `yt-download --version` em um novo processo. A verificação usa a versão da `main` e consulta a última release se não conseguir ler a versão da branch. O pip instala a partir do GitHub e precisa do Git no PATH.

Para publicar uma versão, consulte o [guia de release](release.md).

### Downloads Paralelos
Para playlists grandes, ative downloads paralelos:
```bash
yt-download --config
# Escolha "Sim" para downloads paralelos
# Configure máximo de downloads simultâneos (recomendado: 3)
```

### Tratamento de Duplicatas
Configurável via `--config`:
- **Skip**: Pula arquivos que já existem
- **Overwrite**: Sobrescreve arquivos existentes  
- **Rename**: Adiciona numeração (arquivo_1.mp3)

## 🐛 Solução de Problemas

### Diagnóstico Automático
```bash
# Primeira coisa a fazer em caso de problemas
yt-download --check
```

### Problemas Comuns

**❌ FFmpeg não encontrado**
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian  
sudo apt install ffmpeg

# Verificar instalação
yt-download --check
```

**❌ YouTube offline/degradado**
- Problema temporário de conectividade
- Use VPN se estiver em região restrita
- Aguarde alguns minutos e tente novamente

**❌ Vídeo não disponível**
- Vídeo privado, removido ou com restrições
- Verifique se o link está correto
- Teste com outro vídeo público

**🐌 Downloads lentos**
- Use qualidades menores (128k, 192k)
- Desative downloads paralelos
- Verifique sua internet

### Logs para Debug
```bash
# Configurar logs detalhados
yt-download --config
# Escolha log level: DEBUG

# Ver logs em tempo real
tail -f yt_download.log
```

## ⚡ Performance

### Benchmarks Típicos
- **Vídeo único (4min, 320kbps)**: ~30-60 segundos
- **Playlist (20 vídeos)**: ~8-15 minutos (sequencial)
- **Playlist (20 vídeos)**: ~3-6 minutos (paralelo)
- **Velocidade média**: 2-5 MB/s (depende da internet)

### Otimizações Implementadas
- ✅ **Downloads paralelos** para playlists
- ✅ **Retry automático** com backoff exponencial
- ✅ **Validação prévia** de URLs para evitar falhas
- ✅ **Cache de metadados** para evitar re-downloads
- ✅ **Compressão otimizada** por formato

### Dicas de Performance
```bash
# Para máxima velocidade em playlists
yt-download --config
# Ative: parallel_downloads = true
# Configure: max_parallel_downloads = 3-5

# Para economizar banda/espaço
# Use qualidades menores: 128k ou 192k
```

## 🗑️ Desinstalação

Para remover completamente o yt-download do seu sistema:

```bash
# Desinstalar o pacote
pip uninstall yt-download -y

# Verificar se foi removido
yt-download --version  # Deve retornar "command not found"
```


## 🤝 Contribuindo

1. Fork o projeto
2. Crie uma branch para sua feature (`git checkout -b feature/MinhaFeature`)
3. Commit suas mudanças (`git commit -m 'Add: Minha nova feature'`)
4. Push para a branch (`git push origin feature/MinhaFeature`)
5. Abra um Pull Request

## 📄 Licença

Este projeto está sob a licença MIT. Veja o arquivo [LICENSE](LICENSE) para detalhes.

## ⚠️ Aviso Legal

Esta ferramenta é destinada apenas para uso pessoal e educacional. Respeite os direitos autorais e os termos de serviço do YouTube. O download de conteúdo protegido por direitos autorais pode violar os termos de uso das plataformas.

## 👨‍💻 Autor

**David Oliveira**
- LinkedIn: [olivr-davidg](https://www.linkedin.com/in/olivr-davidg)
- GitHub: [@0livrdavid](https://github.com/0livrdavid)

---

⭐ Se este projeto te ajudou, considera dar uma estrela no GitHub!

### Compatibilidade com o YouTube

O motor requer Node.js 22+ ou Deno 2.3+ disponível no PATH e o pacote
`yt-dlp-ejs`, incluído na dependência `yt-dlp[default]`. Antes de baixar,
o aplicativo verifica esses componentes. Falhas na consulta de versões não impedem downloads.

Use `/update-engine` no modo interativo ou `yt-download --update-engine`
para atualizar o motor e suas dependências pelo pip do mesmo Python.
A instalação exige confirmação e não instala Node/Deno. Após atualizar,
encerre e abra novamente o aplicativo. `/update` continua atualizando o
aplicativo a partir do GitHub.

`yt-download --check` mostra as versões e o runtime encontrado. Avisos do
YouTube ficam visíveis; erros 403 ou de desafios JavaScript recebem orientação
específica. Nem todo 403 é causado por versão: restrições de acesso e bloqueios
temporários podem continuar exigindo diagnóstico.
