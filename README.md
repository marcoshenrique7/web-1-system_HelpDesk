# HelpDesk

Sistema web para abertura, encaminhamento e acompanhamento de chamados entre setores de uma organização. Desenvolvido como trabalho final da disciplina Laboratório de Programação Web I (LPW I).

## Tecnologias

- Python 3.12 e Django 6.1
- PostgreSQL 16
- Docker e Docker Compose
- Bootstrap, HTML, CSS e JavaScript

## Executar pela primeira vez com Docker

### Pré-requisitos

- Git
- Docker Desktop instalado e em execução (inclui Docker Compose)

Não é necessário instalar Python nem PostgreSQL na máquina para seguir este tutorial.

### 1. Baixar o projeto

No PowerShell, clone o repositório e entre na pasta:

```powershell
git clone https://github.com/marcoshenrique7/web-1-system_HelpDesk.git
Set-Location web-1-system_HelpDesk
```

Se o projeto já estiver clonado, abra o PowerShell na pasta do projeto.

### 2. Criar e configurar o arquivo `.env`

Crie sua configuração local a partir do exemplo:

```powershell
Copy-Item .env.example .env
notepad .env
```

No arquivo, substitua `SECRET_KEY` e `POSTGRES_PASSWORD` por valores próprios. Mantenha `DEBUG=True` para a execução local e `DB_HOST=db` para a conexão entre os serviços do Compose. Salve e feche o arquivo antes de continuar. O `.env` é ignorado pelo Git e não deve ser enviado ao repositório.

O exemplo já informa as demais variáveis necessárias (`POSTGRES_DB`, `POSTGRES_USER`, `DB_PORT` e `ALLOWED_HOSTS`).

### 3. Construir e iniciar a aplicação e o banco

```powershell
docker compose up -d
```

O Compose constrói a imagem da aplicação ao iniciar e instala as dependências de `requirements.txt` durante esse processo. Se as dependências não mudaram, o Docker reaproveita o cache do build. Na primeira execução, ele também baixa a imagem do PostgreSQL. O serviço web só inicia depois que o banco informar que está pronto. Confira o estado dos serviços:

```powershell
docker compose ps
```

Aguarde o banco ficar `healthy` e o serviço `web` ficar ativo.

### 4. Aplicar as migrações

O Compose **não aplica as migrações automaticamente**. Execute este comando na primeira inicialização e sempre que uma nova migração for adicionada ao projeto:

```powershell
docker compose exec web python manage.py migrate
```

As migrações criam as tabelas e cadastram os status e níveis de prioridade iniciais.

### 5. Criar o usuário administrador

```powershell
docker compose exec web python manage.py createsuperuser
```

Siga as instruções no terminal para informar e-mail/nome de usuário e senha. Essa conta terá acesso administrativo ao HelpDesk.

### 6. Acessar e preparar o sistema

Abra [http://localhost:8000](http://localhost:8000) e entre com o e-mail informado ao criar o superusuário ou com o nome de usuário, usando a senha definida. Para começar a usar os chamados:

1. Cadastre um ou mais setores na área **Setores**.
2. Cadastre os usuários que usarão o sistema e associe cada um aos setores correspondentes.
3. Crie e acompanhe chamados. Os status e prioridades padrão já foram inseridos pelas migrações.

### Comandos úteis

Ver os registros da aplicação:

```powershell
docker compose logs -f web
```

Parar os serviços sem apagar os dados do banco:

```powershell
docker compose down
```

Iniciar novamente depois de parar:

```powershell
docker compose up -d
```

Forçar uma reconstrução manual da imagem:

```powershell
docker compose up --build -d
```

O serviço `web` está configurado com `pull_policy: build`, então o comando simples `docker compose up -d` também verifica e reconstrói a imagem usando o cache do Docker.

O banco fica no volume Docker `postgres_data`, que é preservado por `docker compose down`. **Não use `docker compose down -v`** se quiser manter os dados: a opção `-v` remove o volume e apaga o banco local. Anexos e fotos enviados são arquivos locais na pasta `media/` do projeto; faça cópia dessa pasta se precisar preservá-los fora da máquina.

## Funcionalidades

- Autenticação, edição de perfil (incluindo foto) e alteração de senha.
- Cadastro, consulta, edição e ativação/desativação de usuários.
- Cadastro, consulta, edição e ativação/desativação de setores, com associação de usuários a um ou mais setores.
- Criação, consulta, edição, cancelamento e exclusão de chamados.
- Listas filtráveis e quadro Kanban para acompanhar chamados.
- Atribuição de chamados a responsáveis e encaminhamento entre setores.
- Gerenciamento de status e prioridades, com detalhe dos registros.
- Comentários, interações, anexos e histórico de encaminhamento no detalhe do chamado.
- Dependências entre chamados, alertas de espera e reabertura dentro do prazo configurado.
- Notificações dentro do sistema e verificação de prazos com possível aumento de prioridade ao acessar o painel, a lista, o Kanban ou o detalhe do chamado.
- Painel administrativo com chamados por status, setor e responsável, além do tempo médio de conclusão.
- FAQ com consulta e gerenciamento administrativo.

## Estrutura do projeto

| Aplicativo ou diretório | Responsabilidade |
|---|---|
| `accounts` | Autenticação, usuários e perfis. |
| `organization` | Setores e vínculos organizacionais. |
| `tickets` | Chamados, fluxo, status, prioridades, notificações e registros relacionados. |
| `faq` | Perguntas frequentes. |
| `config` | Configurações e rotas principais do Django. |
| `artefacts/docs` | Enunciado da disciplina e documento de requisitos atualizado do sistema. |
| `artefacts/diagrams` | Diagramas do projeto: classes, DER e casos de uso. |

## Documentos da atividade

Todos os documentos exigidos pela atividade estão na pasta [`artefacts`](artefacts), anexados ao repositório:

| Documento | Arquivo |
|---|---|
| Diagrama de Classes (entidades, atributos, tipos de dados e multiplicidades), em PNG | [`artefacts/diagrams/class_diagram.png`](artefacts/diagrams/class_diagram.png) |
| Código-fonte do Diagrama de Classes (PlantUML) | [`artefacts/diagrams/class_diagram.puml`](artefacts/diagrams/class_diagram.puml) |
| Modelo Entidade-Relacionamento (DER) | [`artefacts/diagrams/modelo_DER.png`](artefacts/diagrams/modelo_DER.png) |
| Diagrama de Casos de Uso | [`artefacts/diagrams/usecase_diagram.png`](artefacts/diagrams/usecase_diagram.png) |
| Requisitos funcionais e não funcionais (RF e RNF) | [`artefacts/docs/RF e RNF.pdf`](artefacts/docs/RF%20e%20RNF.pdf) |
| Enunciado do trabalho final da disciplina | [`artefacts/docs/Enunciado do Trabalho Final - LPW I (ADS).pdf`](artefacts/docs/Enunciado%20do%20Trabalho%20Final%20-%20LPW%20I%20(ADS).pdf) |

## Documentação e escopo

O [documento de requisitos](artefacts/docs/RF%20e%20RNF.pdf) descreve os recursos implementados no código. O [enunciado da disciplina](artefacts/docs/Enunciado%20do%20Trabalho%20Final%20-%20LPW%20I%20(ADS).pdf) permanece como referência original da atividade. Os diagramas exigidos (classes, DER e casos de uso) estão listados na seção [Documentos da atividade](#documentos-da-atividade).

A configuração Docker usa o servidor de desenvolvimento do Django (`runserver`) e `DEBUG=True`; ela serve para demonstração e desenvolvimento local, não para implantação em produção.

## 👩‍💻 Contribuidores

<table border="0" cellpadding="0" cellspacing="0">
  <tr>
    <td align="center" valign="top">
      <a href="https://github.com/P-Luiz">
        <img src="https://images.weserv.nl/?url=github.com/P-Luiz.png&w=100&h=100&fit=cover&mask=circle"
             width="100px;" alt="Foto de P-Luiz"/>
        <br />
        <sub><b>P-Luiz</b></sub>
      </a>
    </td>
    <td align="center" valign="top">
      <a href="https://github.com/marcoshenrique7">
        <img src="https://images.weserv.nl/?url=github.com/marcoshenrique7.png&w=100&h=100&fit=cover&mask=circle"
             width="100px;" alt="Foto de Marcos Henrique"/>
        <br />
        <sub><b>Marcos Henrique</b></sub>
      </a>
    </td>
    <td align="center" valign="top">
      <a href="https://github.com/Thaylon-B">
        <img src="https://images.weserv.nl/?url=github.com/Thaylon-B.png&w=100&h=100&fit=cover&mask=circle"
             width="100px;" alt="Foto de Thaylon-B"/>
        <br />
        <sub><b>Thaylon-B</b></sub>
      </a>
    </td>
  </tr>
</table>
