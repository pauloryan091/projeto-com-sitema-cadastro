from flask import Flask, request, jsonify, session, send_from_directory
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'chave_super_secreta_dev_sistema_agendamento_2025'

# Configuração do banco de dados
engine = create_engine('sqlite:///cadastro.db', echo=True)
Base = declarative_base()
Session = sessionmaker(bind=engine)
db_session = Session()

# Configuração CORS
CORS(app, 
     supports_credentials=True,
     origins=["http://localhost:5000", "http://127.0.0.1:5000", "http://localhost:3000", "http://127.0.0.1:3000"],
     allow_headers=["Content-Type", "Authorization"],
     methods=["GET", "POST", "PUT", "DELETE"])

# Configuração de sessão
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = False
app.config['SESSION_COOKIE_HTTPONLY'] = True

# Modelo apenas de Usuário
class Usuario(Base):
    __tablename__ = 'usuario'
    
    id = Column(Integer, primary_key=True)
    nome = Column(String(100), nullable=False)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    telefone = Column(String(20))
    senha = Column(String(200), nullable=False)
    foto_perfil = Column(Text)
    data_cadastro = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'nome': self.nome,
            'username': self.username,
            'email': self.email,
            'telefone': self.telefone,
            'foto_perfil': self.foto_perfil,
            'data_cadastro': self.data_cadastro.strftime('%d/%m/%Y %H:%M:%S')
        }

# Cria o banco se não existir
Base.metadata.create_all(engine)

# Adiciona usuário demo se não existir
try:
    if not db_session.query(Usuario).first():
        # Usuário demo padrão
        usuario_demo = Usuario(
            nome='Usuário Demo',
            username='senac',
            email='demo@senac.com',
            telefone='(61) 99999-9999',
            senha=generate_password_hash('123'),
            foto_perfil=None
        )
        db_session.add(usuario_demo)
        db_session.commit()
        print("✅ Usuário demo adicionado ao banco de dados")
        print("👤 Usuário: senac | Senha: 123")
except Exception as e:
    print("Erro ao adicionar usuário demo:", e)
    db_session.rollback()

# Função auxiliar para obter sessão do banco
def get_db_session():
    return Session()

# ========== ROTAS PARA SERVIR ARQUIVOS ESTÁTICOS ==========
@app.route('/')
def serve_index():
    return send_from_directory('.', 'index.html')

@app.route('/<path:filename>')
def serve_static_files(filename):
    return send_from_directory('.', filename)

# ========== ENDPOINTS DA API ==========

# VERIFICA SE USUÁRIO ESTÁ LOGADO
@app.route('/api/check-auth', methods=['GET'])
def check_auth():
    print("Check Auth - Session:", dict(session))
    if 'usuario_id' in session:
        db = get_db_session()
        usuario = db.query(Usuario).get(session['usuario_id'])
        if usuario:
            response = jsonify({
                'logado': True,
                'usuario': usuario.to_dict()
            })
            db.close()
            return response
        db.close()
    return jsonify({'logado': False})

# CADASTRO - API
@app.route('/api/cadastro', methods=['POST'])
def cadastro():
    db = get_db_session()
    try:
        data = request.get_json()
        
        nome = data.get('nome', '').strip()
        username = data.get('username', '').strip().lower()
        email = data.get('email', '').strip().lower()
        telefone = data.get('telefone', '')
        senha = data.get('senha', '')
        foto_perfil = data.get('foto_perfil')

        # Validações
        if not all([nome, username, email, senha]):
            db.close()
            return jsonify({'success': False, 'message': 'Todos os campos obrigatórios devem ser preenchidos'}), 400

        if len(senha) < 6:
            db.close()
            return jsonify({'success': False, 'message': 'Senha deve ter pelo menos 6 caracteres'}), 400

        if len(username) < 3:
            db.close()
            return jsonify({'success': False, 'message': 'Nome de usuário deve ter pelo menos 3 caracteres'}), 400

        # Verifica se email ou username já existem
        usuario_existente = db.query(Usuario).filter(
            (Usuario.email == email) | (Usuario.username == username)
        ).first()
        
        if usuario_existente:
            db.close()
            if usuario_existente.email == email:
                return jsonify({'success': False, 'message': 'E-mail já cadastrado!'}), 400
            else:
                return jsonify({'success': False, 'message': 'Nome de usuário já está em uso!'}), 400

        # Cria novo usuário
        senha_hash = generate_password_hash(senha)
        novo_usuario = Usuario(
            nome=nome,
            username=username,
            email=email,
            telefone=telefone,
            senha=senha_hash,
            foto_perfil=foto_perfil
        )
        
        db.add(novo_usuario)
        db.commit()

        # Login automático após cadastro
        session['usuario_id'] = novo_usuario.id
        session.permanent = True
        
        response_data = {
            'success': True,
            'message': f'Bem-vindo, {nome}! Cadastro realizado com sucesso.',
            'usuario': novo_usuario.to_dict()
        }
        
        db.close()
        return jsonify(response_data), 201

    except Exception as e:
        print("Erro no cadastro:", e)
        db.rollback()
        db.close()
        return jsonify({'success': False, 'message': 'Erro interno do servidor'}), 500

# LOGIN - API (Aceita email OU username)
@app.route('/api/login', methods=['POST'])
def login():
    db = get_db_session()
    try:
        data = request.get_json()
        
        login = data.get('login', '').strip().lower()
        senha = data.get('senha', '')

        if not login or not senha:
            db.close()
            return jsonify({'success': False, 'message': 'Usuário/e-mail e senha são obrigatórios'}), 400

        # Busca usuário por email OU username
        usuario = db.query(Usuario).filter(
            (Usuario.email == login) | (Usuario.username == login)
        ).first()

        if usuario and check_password_hash(usuario.senha, senha):
            session['usuario_id'] = usuario.id
            session.permanent = True
            
            print(f"Login realizado - User ID: {usuario.id}")
            
            response_data = {
                'success': True,
                'message': f'Bem-vindo de volta, {usuario.nome}!',
                'usuario': usuario.to_dict()
            }
            
            db.close()
            return jsonify(response_data)
        else:
            db.close()
            return jsonify({'success': False, 'message': 'Usuário/e-mail ou senha incorretos'}), 401

    except Exception as e:
        print("Erro no login:", e)
        db.close()
        return jsonify({'success': False, 'message': 'Erro interno do servidor'}), 500

# LOGOUT - API
@app.route('/api/logout', methods=['POST'])
def logout():
    session.pop('usuario_id', None)
    return jsonify({'success': True, 'message': 'Logout realizado com sucesso'})

# PERFIL - API
@app.route('/api/perfil', methods=['GET', 'PUT'])
def perfil():
    db = get_db_session()
    try:
        if 'usuario_id' not in session:
            db.close()
            return jsonify({'success': False, 'message': 'Usuário não autenticado'}), 401
        
        usuario = db.query(Usuario).get(session['usuario_id'])
        
        if request.method == 'GET':
            response_data = {
                'success': True,
                'usuario': usuario.to_dict()
            }
            db.close()
            return jsonify(response_data)
        
        elif request.method == 'PUT':
            data = request.get_json()
            
            # Atualizar dados permitidos
            if 'nome' in data:
                usuario.nome = data['nome'].strip()
            if 'telefone' in data:
                usuario.telefone = data['telefone']
            if 'foto_perfil' in data:
                usuario.foto_perfil = data['foto_perfil']
            
            db.commit()
            
            response_data = {
                'success': True,
                'message': 'Perfil atualizado com sucesso!',
                'usuario': usuario.to_dict()
            }
            
            db.close()
            return jsonify(response_data)

    except Exception as e:
        print("Erro no perfil:", e)
        db.rollback()
        db.close()
        return jsonify({'success': False, 'message': 'Erro ao processar perfil'}), 500

# ROTA PARA LISTAR USUÁRIOS (APENAS PARA TESTE/ADMIN)
@app.route('/api/usuarios', methods=['GET'])
def listar_usuarios():
    db = get_db_session()
    try:
        usuarios = db.query(Usuario).all()
        usuarios_list = [usuario.to_dict() for usuario in usuarios]
        db.close()
        return jsonify(usuarios_list)
    except Exception as e:
        print("Erro ao listar usuários:", e)
        db.close()
        return jsonify({'success': False, 'message': 'Erro ao carregar usuários'}), 500

# DASHBOARD SIMPLES - API
@app.route('/api/dashboard', methods=['GET'])
def dashboard():
    db = get_db_session()
    try:
        if 'usuario_id' not in session:
            db.close()
            return jsonify({'success': False, 'message': 'Usuário não autenticado'}), 401
        
        usuario = db.query(Usuario).get(session['usuario_id'])
        
        # Estatísticas simples
        total_usuarios = db.query(Usuario).count()
        
        response_data = {
            'success': True,
            'mensagem': f'Bem-vindo ao sistema, {usuario.nome}!',
            'estatisticas': {
                'total_usuarios': total_usuarios,
                'seu_cadastro': usuario.data_cadastro.strftime('%d/%m/%Y')
            },
            'usuario': usuario.to_dict()
        }
        
        db.close()
        return jsonify(response_data)

    except Exception as e:
        print("Erro no dashboard:", e)
        db.close()
        return jsonify({'success': False, 'message': 'Erro ao carregar dashboard'}), 500

# Health check
@app.route('/api/health', methods=['GET'])
def health_check():
    db = get_db_session()
    try:
        total_usuarios = db.query(Usuario).count()
        db.close()
        return jsonify({
            'status': 'online', 
            'message': 'Sistema de Cadastro API está funcionando!',
            'total_usuarios': total_usuarios,
            'timestamp': datetime.utcnow().isoformat(),
            'banco_dados': 'cadastro.db'
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': 'Erro ao conectar com o banco',
            'error': str(e)
        }), 500

if __name__ == '__main__':
    print("🚀 Iniciando Sistema de Cadastro...")
    print("📊 Banco de dados: cadastro.db")
    print("👤 Usuário demo: senac | Senha: 123")
    print("📧 Endpoints disponíveis:")
    print("   POST /api/cadastro - Cadastrar usuário")
    print("   POST /api/login - Fazer login (email ou username)")
    print("   POST /api/logout - Fazer logout")
    print("   GET  /api/check-auth - Verificar autenticação")
    print("   GET  /api/dashboard - Dashboard do usuário")
    print("   GET/PUT /api/perfil - Perfil do usuário")
    print("   GET  /api/usuarios - Listar todos usuários (teste)")
    print("   GET  /api/health - Health check")
    print("\n🌐 Acesse: http://localhost:5000")
    print("💾 Dados salvos em: cadastro.db")
    app.run(debug=True, port=5000, host='0.0.0.0')

    from flask import Flask, request, jsonify, session, send_from_directory
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, scoped_session
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = 'chave_super_secreta_dev_sistema_agendamento_2025'

# Configuração do banco de dados
engine = create_engine('sqlite:///cadastro.db', echo=True)
Base = declarative_base()

# Usar scoped_session para evitar conflitos
db_session = scoped_session(sessionmaker(bind=engine))

# ... resto do código permanece igual ...