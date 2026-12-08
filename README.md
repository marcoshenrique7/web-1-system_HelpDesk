
# HelpDesk — Sistema de Gerenciamento de Chamados

Sistema web para gerenciamento e acompanhamento de chamados entre setores de uma empresa, desenvolvido como trabalho final da disciplina de Laboratório de Programação Web I.

O objetivo do sistema é centralizar as solicitações internas, facilitando a comunicação entre os setores, a distribuição de tarefas e o acompanhamento da resolução dos chamados.

## Funcionalidades

O sistema contará com as seguintes funcionalidades:

- **Gerenciamento de usuários:** cadastro, consulta, edição e exclusão de usuários, com associação aos respectivos setores.
- **Gerenciamento de setores:** cadastro e organização dos setores da empresa.
- **Gerenciamento de chamados:** abertura, edição, consulta, cancelamento e acompanhamento em lista ou quadro Kanban, com movimentação entre status.
- **Atribuição de chamados:** direcionamento de chamados para um ou mais setores responsáveis.
- **Gerenciamento de prioridades:** classificação dos chamados em baixa, média, alta e crítica.
- **Gerenciamento de status:** acompanhamento dos chamados conforme suas etapas de atendimento.
- **Comentários e anexos:** comunicação entre solicitantes e responsáveis, com possibilidade de anexar arquivos e imagens.
- **FAQ:** disponibilização de perguntas frequentes e suas respectivas respostas.

## Regras de negócio

- O administrador será responsável pelo cadastro e gerenciamento dos usuários.
- Cada usuário estará associado a um setor da empresa.
- Um usuário não poderá abrir chamados destinados ao próprio setor.
- Um chamado poderá ser destinado a um ou mais setores.
- Usuários dos setores responsáveis poderão assumir chamados disponíveis.
- O solicitante poderá editar ou cancelar um chamado enquanto ele não tiver sido assumido.
- Os chamados possuirão os seguintes status: Aberto, Em andamento, Concluído e Cancelado.
- As prioridades serão classificadas em Baixa, Média, Alta e Crítica.
- A prioridade poderá aumentar automaticamente quando o prazo definido para o chamado for ultrapassado.

## Tecnologias utilizadas

- **Python:** linguagem de programação.
- **Django:** framework web utilizado no desenvolvimento.
- **HTML, CSS e JavaScript:** tecnologias utilizadas na interface.
- **Bootstrap:** framework CSS para construção de uma interface responsiva.
- **SQLite/PostgreSQL:** banco de dados a ser definido.
- **Git e GitHub:** controle de versão e colaboração.

## Estrutura do projeto

O projeto está organizado em quatro aplicativos Django, separados conforme suas responsabilidades:

| Aplicativo | Responsabilidade |
|---|---|
| `accounts` | Gerenciamento de usuários e autenticação. |
| `organization` | Gerenciamento dos setores da empresa. |
| `tickets` | Gerenciamento de chamados, status, prioridades, comentários e anexos. |
| `faq` | Gerenciamento das perguntas frequentes. |

O diretório `config` contém as configurações gerais do projeto Django, incluindo configurações, rotas principais e inicialização da aplicação.

## Requisitos para execução

- Python instalado.
- Django.
- Git.

## Instalação e execução

**1. Clonar o repositório**

```bash
git clone URL_DO_REPOSITORIO
```

**2. Acessar a pasta do projeto**

```bash
cd web-1-system_HelpDesk
```

**3. Criar o ambiente virtual**

```bash
python -m venv .venv
```

**4. Ativar o ambiente virtual**

Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux:

```bash
source .venv/bin/activate
```

**5. Instalar as dependências**

```bash
pip install -r requirements.txt
```

**6. Executar as migrações do banco de dados**

```bash
python manage.py migrate
```

**7. Criar o administrador inicial**

```bash
python manage.py createsuperuser
```

**8. Iniciar o servidor de desenvolvimento**

```bash
python manage.py runserver
```

Após iniciar o servidor, acesse:

http://127.0.0.1:8000/

## Perfis e gerenciamento

O superusuário inicial, criado com `createsuperuser`, entra na interface do HelpDesk
e pode criar administradores do aplicativo. O perfil **Administrador** gerencia
usuários e setores pela interface do app (`/accounts/users/` e
`/organization/sectors/`); apenas o superusuário pode promover outra conta a
administrador. Esse perfil não recebe privilégios de superusuário nem precisa usar o
Django Admin. Cada usuário criado deve estar associado a pelo menos um setor.

O perfil **Usuário comum** pode entrar em `/accounts/login/`, editar os próprios dados
e alterar a própria senha, mas não pode gerenciar usuários ou setores. As operações de
chamados descritas nos requisitos pertencem ao módulo `tickets`, que ainda está em
desenvolvimento e deverá aplicar suas próprias regras por usuário e setor.

## Documentação

Os requisitos funcionais e não funcionais do sistema estão disponíveis no diretório `artefacts/`.

- `artefacts/RF e RNF.pdf` — Documento de requisitos funcionais e não funcionais.

## Equipe

Projeto desenvolvido em equipe por três integrantes, como atividade avaliativa da disciplina de Laboratório de Programação Web I (LPW I).

Pedro Luiz Porto Araújo 

Marcos Henrique Brito Souza

Thaylon Brenner Silva Guimarães 


**Status do projeto:** Em desenvolvimento.
