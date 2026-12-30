# Como publicar uma versão do yt-download

O comando `yt-download --update` e o atalho `/update` executam o mesmo fluxo em `yt_download/updater.py`. O modo interativo também consulta as versões do aplicativo e do motor em segundo plano, com cache de 24 horas. Para testar uma publicação sem aguardar o cache, use `/system` → **Verificar novamente**. O atualizador compara a versão instalada com `__version__` na `main` pública. Só consulta `releases/latest` se não conseguir ler essa versão. Após confirmação, executa o pip do próprio Python com `--upgrade git+https://github.com/0livrdavid/yt-download.git` e inclui `--user` fora de ambientes virtuais.

**A atualização fica disponível quando a nova versão chega à branch principal.** A tag e a release registram a publicação e oferecem pacotes para instalação manual. Mantenha a branch padrão em `main`. O comando `/update-engine` atualiza o yt-dlp e o EJS separadamente.

## 1. Preparar

- Confira `git status -sb`, a última release e a ponta de `origin/main`. Resolva divergências antes de publicar. Preserve alterações alheias.
- Escolha um número maior no formato `X.Y.Z`. Use correção para bugs, versão menor para recursos compatíveis e versão maior para quebras de compatibilidade.
- Atualize **os três arquivos**. Em `yt_download/__init__.py`, mantenha `__version__ = "X.Y.Z"` com aspas duplas, como exige o leitor das versões anteriores. Em `pyproject.toml` e `setup.py`, use o mesmo número sem o prefixo `v`.
- Confira as dependências em `pyproject.toml`, `setup.py` e `requirements.txt`. O Playwright é opcional e instalado separadamente em `~/.yt-download/moises/venv`.
- Atualize o README, revise a lista de arquivos e prepare as notas da release com novidades, requisitos, instruções de atualização e testes realizados.

Na raiz do repositório, confira a versão e a disponibilidade da tag. Os exemplos usam um shell compatível com Bash ou Zsh.

```sh
VERSION=$(python3 -c 'from yt_download import __version__; print(__version__)')
TAG="v$VERSION"
git fetch origin main --tags
git status -sb
git log --oneline --left-right origin/main...HEAD
git tag --list "$TAG"
git ls-remote --tags origin "refs/tags/$TAG"
grep -nE '(__version__|version) *=' yt_download/__init__.py pyproject.toml setup.py
```

Se a tag já existir, confira se a publicação está incompleta antes de prosseguir. Nunca mova uma tag publicada.

## 2. Validar o conteúdo a publicar

Execute a suíte com as dependências do projeto, FFmpeg e ffprobe disponíveis. Verifique se os testes com áudio sintético realmente rodaram. Revise o diff e adicione explicitamente apenas os arquivos da release ao índice. Exclua credenciais, dados de sessão, perfis, logs, áudios e arquivos de build.

```sh
python3 -m unittest discover -v
python3 -m yt_download.main --version
git diff --check
git diff --cached --check
git diff --cached --stat
git diff --cached
```

Para mudanças no Moises, teste uma música e uma playlist com áudio sintético. Use uma conta autorizada, confirme a presença de cada faixa após reabrir a biblioteca e verifique cancelamento, preferências e falhas parciais. Os testes locais automatizados não enviam arquivos ao serviço.

## 3. Gerar os pacotes

Depois de revisar o índice, crie o commit local. Gere o wheel e o pacote de fontes em uma pasta limpa a partir desse commit. O exemplo usa Python com setuptools e wheel já disponíveis. Ajuste `BUILD_PYTHON` se o ambiente de build for diferente.

```sh
git commit -m "Release $TAG — resumo da mudança"
BUILD_PYTHON=python3
BUILD_DIR=$(mktemp -d)
git archive HEAD | tar -x -C "$BUILD_DIR"
(
  cd "$BUILD_DIR" || exit 1
  "$BUILD_PYTHON" -c 'from setuptools import build_meta as b; b.build_sdist("dist"); b.build_wheel("dist")'
)
WHEEL="$BUILD_DIR/dist/yt_download-$VERSION-py3-none-any.whl"
SDIST="$BUILD_DIR/dist/yt_download-$VERSION.tar.gz"
unzip -l "$WHEEL"
tar -tzf "$SDIST"
python3 -m pip install --dry-run --ignore-installed "$WHEEL"
```

Confira o número de versão nos metadados, a presença dos módulos novos nos dois pacotes e a resolução de dependências. Se algo falhar, corrija e gere os pacotes novamente a partir do commit final.

## 4. Publicar

Com autorização de publicação, confirme que `HEAD` é a `main` revisada. Envie a branch e somente a tag desta versão no mesmo push. O exemplo da release usa a CLI `gh` autenticada e um arquivo externo de notas em `$BUILD_DIR/notas.md` preparado antes deste passo.

```sh
git tag -a "$TAG" -m "Release $TAG"
git push --atomic origin main "refs/tags/$TAG"
gh release create "$TAG" "$WHEEL" "$SDIST" --repo 0livrdavid/yt-download \
  --verify-tag --latest --title "$TAG — resumo da mudança" \
  --notes-file "$BUILD_DIR/notas.md"
```

Sem `gh`, use [GitHub Releases](https://github.com/0livrdavid/yt-download/releases) ou a API. Selecione a tag já enviada, anexe ambos os pacotes e publique como release estável mais recente. Se o upload falhar depois do push, retome na mesma tag e confira os anexos antes de publicar.

## 5. Conferir a atualização

- Compare `git rev-parse HEAD`, `git rev-parse "$TAG^{}"` e as referências remotas em `git ls-remote origin refs/heads/main "refs/tags/$TAG^{}"`. Os commits devem coincidir.
- Confira o [arquivo de versão da main](https://raw.githubusercontent.com/0livrdavid/yt-download/main/yt_download/__init__.py) e a [última release](https://github.com/0livrdavid/yt-download/releases/latest), incluindo a versão, as notas e os dois anexos.
- Em uma instalação de teste da versão anterior, fora do checkout, execute os comandos abaixo em processos separados. Use um diretório de usuário isolado com suporte a `pip --user`. Um venv comum desativa o site de usuário que o atualizador utiliza.

```sh
yt-download --version
yt-download --update
yt-download --version
yt-download --update
```

Confirme a primeira atualização. Verifique se a segunda execução informa que a versão já está atualizada. Se a URL raw ainda servir a versão antiga, aguarde a renovação do cache e teste de novo. Se houver um defeito em uma versão já publicada, lance uma nova versão de correção.
