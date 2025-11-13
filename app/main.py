from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
from app.config import config
from app.modules.database import db, NIVEIS_SEGURANCA
from app.modules.face_recognition import face_system
import os
import json
import logging
from werkzeug.utils import secure_filename
from datetime import datetime
from psycopg2.extras import RealDictCursor
import time
import face_recognition
import numpy as np

logger = logging.getLogger(__name__)

def create_app():
    app = Flask(__name__)
    CORS(app)
    
    app.config['DEBUG'] = config.DEBUG
    app.config['SECRET_KEY'] = config.SECRET_KEY

    app.config['JSONIFY_PRETTYPRINT_REGULAR'] = False
    
    os.makedirs('data/uploads', exist_ok=True)
    os.makedirs('data/cofre', exist_ok=True)
    
    @app.route('/')
    def index():
        system_status = face_system.get_system_status()
        return jsonify({
            'status': 'online',
            'sistema': 'Cofre Segurança Facial - DEBUG MODE',
            'versao': '1.0.0',
            'embeddings_carregados': system_status['total_embeddings'],
            'pessoas_cadastradas': system_status['total_pessoas'],
            'threshold': system_status['threshold'],
            'min_confidence': system_status['min_confidence']
        })
    
    @app.route('/health')
    def health_check():
        system_status = face_system.get_system_status()
        return jsonify({
            'status': 'healthy', 
            'message': 'Sistema operacional',
            'embeddings_carregados': system_status['total_embeddings'],
            'pessoas_cadastradas': system_status['total_pessoas']
        })
    
    @app.route('/system/status')
    def system_status():
        system_status = face_system.get_system_status()
        return jsonify({
            'status': 'online',
            'database_connected': db.connection is not None and db.connection.closed == 0,
            'system_status': system_status
        })
    
    @app.route('/system/debug/faces')
    def debug_faces():
        system_status = face_system.get_system_status()
        return jsonify(system_status)
    
    @app.route('/system/debug/compare')
    def debug_compare():
        try:
            system_status = face_system.get_system_status()
            
            if len(face_system.known_encodings) < 2:
                return jsonify({'error': 'Precisa de pelo menos 2 embeddings para comparar'})

            encoding1 = face_system.known_encodings[0]
            encoding2 = face_system.known_encodings[1]

            euclidean = np.linalg.norm(encoding1 - encoding2)
            face_dist = face_recognition.face_distance([encoding1], encoding2)[0]
            dot_product = np.dot(encoding1, encoding2)
            norm1 = np.linalg.norm(encoding1)
            norm2 = np.linalg.norm(encoding2)
            cosine_sim = dot_product / (norm1 * norm2) if norm1 > 0 and norm2 > 0 else 0
            
            return jsonify({
                'pessoa1': face_system.known_names[0],
                'pessoa2': face_system.known_names[1],
                'comparacao': {
                    'euclidean_distance': round(euclidean, 4),
                    'face_distance': round(face_dist, 4),
                    'cosine_similarity': round(cosine_sim, 4),
                    'confidence': round(1 - face_dist, 4)
                },
                'system_status': system_status
            })
            
        except Exception as e:
            return jsonify({'error': str(e)})
    
    @app.route('/system/reload-faces')
    def reload_faces():
        face_system.load_known_faces()
        return jsonify({
            'status': 'success',
            'message': 'Faces recarregadas com sucesso',
            'system_status': face_system.get_system_status()
        })
    
    @app.route('/config')
    def config_info():
        return jsonify({
            'database_host': config.DB_HOST,
            'database_port': config.DB_PORT,
            'database_name': config.DB_NAME,
            'face_threshold': config.FACE_RECOGNITION_THRESHOLD
        })
    
    @app.route('/db/test')
    def db_test():
        result = db.test_connection()
        return jsonify(result)
    
    @app.route('/db/tables')
    def db_tables():
        result = db.get_tables()
        return jsonify(result)
    
    @app.route('/verificar-admin', methods=['POST'])
    def verificar_admin():
        try:
            data = request.get_json()
            embedding = data.get('embedding')
            
            if embedding is None:
                return jsonify({"status": "error", "message": "Embedding não fornecido"})
            
            is_admin, admin_id = db.verificar_admin(embedding)
            
            if is_admin:
                return jsonify({
                    "status": "success", 
                    "is_admin": True,
                    "message": "Administrador verificado com sucesso"
                })
            else:
                return jsonify({
                    "status": "success",
                    "is_admin": False, 
                    "message": "Acesso negado: necessário privilégio de administrador"
                })
                
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/cadastrar-pessoa', methods=['POST'])
    def cadastrar_pessoa():
        try:
            data = request.get_json()
            nome = data.get('nome')
            embedding = data.get('embedding')
            qualidade = data.get('qualidade', 0.8)
            nivel_seguranca = data.get('nivel_seguranca', 1)
            
            if not nome or embedding is None:
                return jsonify({"status": "error", "message": "Dados incompletos"})
            
            try:
                nivel_seguranca = int(nivel_seguranca)
                if nivel_seguranca not in [0, 1, 2, 3]:
                    return jsonify({"status": "error", "message": "Nível de segurança inválido. Use: 0 (Admin), 1, 2 ou 3"})
            except ValueError:
                return jsonify({"status": "error", "message": "Nível de segurança deve ser um número"})
            
            pessoa_id = db.cadastrar_pessoa(nome, nivel_seguranca)
            
            if pessoa_id:
                success = db.register_face(pessoa_id, embedding, qualidade)
                
                if success:
                    nivel_desc = "Administrador" if nivel_seguranca == 0 else f"Nível {nivel_seguranca}"
                    db.registrar_acesso(pessoa_id, 'cadastro', f'Cadastro de {nome} como {nivel_desc}')

                    face_system.load_known_faces()
                    
                    return jsonify({
                        "status": "success", 
                        "message": f"Pessoa cadastrada com sucesso como {nivel_desc}",
                        "pessoa_id": pessoa_id,
                        "nivel_seguranca": nivel_seguranca
                    })
                else:
                    return jsonify({"status": "error", "message": "Erro ao registrar rosto"})
            else:
                return jsonify({"status": "error", "message": "Erro ao cadastrar pessoa"})
                
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/buscar-pessoa', methods=['GET'])
    def buscar_pessoa():
        try:
            nome = request.args.get('nome', '')
            
            if not nome:
                return jsonify({"status": "error", "message": "Nome não fornecido"})
            
            pessoas = db.buscar_pessoa_por_nome(nome)
            
            return jsonify({
                "status": "success",
                "pessoas": pessoas
            })
            
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/atualizar-nivel', methods=['POST'])
    def atualizar_nivel():
        try:
            data = request.get_json()
            pessoa_id = data.get('pessoa_id')
            novo_nivel = data.get('novo_nivel')
            
            if pessoa_id is None or novo_nivel is None:
                return jsonify({"status": "error", "message": "Dados incompletos"})
            
            try:
                pessoa_id = int(pessoa_id)
                novo_nivel = int(novo_nivel)

                if novo_nivel not in [0, 1, 2, 3]:
                    return jsonify({"status": "error", "message": "Nível de segurança inválido. Use: 0 (Admin), 1, 2 ou 3"})
                    
            except ValueError:
                return jsonify({"status": "error", "message": "IDs devem ser números"})
            
            success = db.atualizar_nivel_seguranca(pessoa_id, novo_nivel)
            
            if success:
                face_system.load_known_faces()
                
                nivel_desc = "Administrador" if novo_nivel == 0 else f"Nível {novo_nivel}"
                return jsonify({
                    "status": "success",
                    "message": f"Nível de segurança atualizado para {nivel_desc}"
                })
            else:
                return jsonify({
                    "status": "error", 
                    "message": "Pessoa não encontrada ou erro na atualização"
                })
                
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/listar-admins', methods=['GET'])
    def listar_admins():
        try:
            admins = db.listar_administradores()

            for admin in admins:
                with db.connection.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute("""
                        SELECT COUNT(*) as total_embeddings, 
                               AVG(qualidade) as qualidade_media
                        FROM embeddings_faciais 
                        WHERE pessoa_id = %s
                    """, (admin['id'],))
                    result = cur.fetchone()
                    admin['total_embeddings'] = result['total_embeddings']
                    admin['qualidade_media'] = round(float(result['qualidade_media'] or 0), 2)
            
            return jsonify({
                "status": "success",
                "admins": admins,
                "total": len(admins)
            })
            
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/meu-nivel', methods=['POST'])
    def meu_nivel():
        try:
            data = request.get_json()
            embedding = data.get('embedding')
            
            if embedding is None:
                return jsonify({"status": "error", "message": "Embedding não fornecido"})
            
            if hasattr(embedding, 'tolist'):
                embedding = embedding.tolist()
            embedding_str = '[' + ','.join(str(x) for x in embedding) + ']'
            
            with db.connection.cursor() as cur:
                cur.execute("""
                    SELECT p.id, p.nome, p.nivel_seguranca, e.embedding <=> %s::vector as distancia
                    FROM pessoas p
                    JOIN embeddings_faciais e ON p.id = e.pessoa_id
                    ORDER BY distancia ASC
                    LIMIT 1
                """, (embedding_str,))
                
                result = cur.fetchone()
                
                if result and result[3] <= 0.4: 
                    nivel = result[2]
                    nivel_descricao = "Administrador" if nivel == 0 else f"Nível {nivel}"
                    return jsonify({
                        "status": "success",
                        "pessoa": {
                            "id": result[0],
                            "nome": result[1],
                            "nivel_seguranca": result[2]
                        },
                        "nivel": nivel,
                        "nivel_descricao": nivel_descricao,
                        "is_admin": nivel == 0
                    })
                else:
                    return jsonify({
                        "status": "success",
                        "pessoa": None,
                        "is_admin": False,
                        "message": "Usuário não reconhecido"
                    })
                    
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/configuracoes/excluir-usuario', methods=['POST'])
    def excluir_usuario():
        try:
            data = request.get_json()
            pessoa_id = data.get('pessoa_id')
            
            if pessoa_id is None:
                return jsonify({"status": "error", "message": "ID da pessoa não fornecido"})
            
            success = db.excluir_pessoa(pessoa_id)
            
            if success:
                face_system.load_known_faces()
                
                return jsonify({
                    "status": "success",
                    "message": "Usuário excluído com sucesso"
                })
            else:
                return jsonify({
                    "status": "error", 
                    "message": "Erro ao excluir usuário"
                })
                
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/configuracoes/listar-usuarios', methods=['GET'])
    def listar_usuarios():
        try:
            usuarios = db.listar_todos_usuarios()
            
            return jsonify({
                "status": "success",
                "usuarios": usuarios
            })
            
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/configuracoes/registros-acesso', methods=['GET'])
    def registros_acesso():
        try:
            limite = request.args.get('limite', 100, type=int)
            registros = db.listar_registros_acesso(limite)
            
            return jsonify({
                "status": "success",
                "registros": registros,
                "total": len(registros)
            })
            
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/cofre/arquivos', methods=['GET'])
    def listar_arquivos_cofre():
        try:
            nivel_usuario = request.args.get('nivel_usuario', type=int)
            
            if nivel_usuario is None:
                return jsonify({"status": "error", "message": "Nível de usuário não fornecido"})

            if nivel_usuario == 0:
                return jsonify({
                    "status": "success",
                    "arquivos": [],
                    "message": "Administradores não têm acesso ao conteúdo do cofre"
                })
            
            arquivos = db.listar_arquivos_cofre(nivel_usuario)
            
            return jsonify({
                "status": "success",
                "arquivos": arquivos,
                "total": len(arquivos)
            })
            
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/cofre/setores', methods=['GET'])
    def listar_setores_cofre():
        try:
            setores = db.listar_setores_cofre()
            
            return jsonify({
                "status": "success",
                "setores": setores
            })
            
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/cofre/upload', methods=['POST'])
    def upload_arquivo_cofre():
        try:
            if 'file' not in request.files:
                return jsonify({"status": "error", "message": "Nenhum arquivo enviado"})
            
            file = request.files['file']
            if file.filename == '':
                return jsonify({"status": "error", "message": "Nome de arquivo vazio"})

            nome_arquivo = request.form.get('nome_arquivo', file.filename)
            descricao = request.form.get('descricao', '')
            setor_id = request.form.get('setor_id', type=int)
            nivel_requerido = request.form.get('nivel_requerido', type=int, default=1)
            pessoa_id = request.form.get('pessoa_id', type=int)
            
            if not setor_id:
                return jsonify({"status": "error", "message": "Setor não especificado"})

            if nivel_requerido not in [1, 2, 3]:
                return jsonify({"status": "error", "message": "Nível de segurança inválido"})

            filename = secure_filename(f"{datetime.now().strftime('%Y%m%d_%H%M%S_')}{file.filename}")
            filepath = os.path.join('data/cofre', filename)
            file.save(filepath)

            file_size = os.path.getsize(filepath)
            file_type = file.filename.split('.')[-1].lower() if '.' in file.filename else 'unknown'

            with db.connection.cursor() as cur:
                cur.execute("""
                    INSERT INTO cofre_arquivos 
                    (nome_arquivo, descricao, setor_id, nivel_requerido, caminho_arquivo, 
                     tamanho_bytes, tipo_arquivo, pessoa_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                """, (nome_arquivo, descricao, setor_id, nivel_requerido, filepath, 
                      file_size, file_type, pessoa_id))
                
                arquivo_id = cur.fetchone()[0]
                db.connection.commit()

                if pessoa_id:
                    db.registrar_acesso(pessoa_id, 'upload_cofre', f'Upload: {nome_arquivo}')
                
                return jsonify({
                    "status": "success",
                    "message": "Arquivo adicionado ao cofre com sucesso",
                    "arquivo_id": arquivo_id
                })
                
        except Exception as e:
            if 'filepath' in locals() and os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/cofre/buscar-pessoa-por-nome', methods=['GET'])
    def buscar_pessoa_por_nome_cofre():
        try:
            nome = request.args.get('nome', '')
            
            if not nome:
                return jsonify({"status": "error", "message": "Nome não fornecido"})
            
            pessoa = db.buscar_pessoa_por_nome_exato(nome)
            
            if pessoa:
                return jsonify({
                    "status": "success",
                    "pessoa": pessoa
                })
            else:
                return jsonify({
                    "status": "error",
                    "message": "Pessoa não encontrada"
                })
                
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    
    @app.route('/face/recognize', methods=['POST'])
    def face_recognize():
        start_time = time.time()
        
        if 'file' not in request.files:
            return jsonify({'error': 'Nenhum arquivo enviado'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'Nome de arquivo vazio'}), 400
        
        filename = secure_filename(file.filename)
        filepath = os.path.join('data/uploads', filename)
        file.save(filepath)
        
        try:
            logger.info("🔄 Iniciando reconhecimento facial...")

            face_system.load_known_faces()
            system_status = face_system.get_system_status()
            logger.info(f"📊 Sistema: {system_status['total_embeddings']} embeddings de {system_status['total_pessoas']} pessoas")
            
            encoding, quality = face_system.extract_face_encoding(filepath)
            
            if encoding is None:
                db.registrar_acesso(None, 'tentativa_falha', 'Nenhum rosto detectado ou qualidade baixa')
                return jsonify({
                    'recognized': False,
                    'access': 'denied',
                    'error': 'Nenhum rosto detectado ou qualidade insuficiente',
                    'message': 'Acesso negado - Rosto não detectado ou qualidade baixa',
                    'quality': quality
                })

            is_valid, quality_msg = face_system.verify_face_quality(encoding)
            if not is_valid:
                db.registrar_acesso(None, 'tentativa_falha', f'Encoding inválido: {quality_msg}')
                return jsonify({
                    'recognized': False,
                    'access': 'denied',
                    'error': f'Encoding facial inválido: {quality_msg}',
                    'message': 'Acesso negado - Problema técnico no reconhecimento'
                })
            
            result = face_system.find_similar_face(encoding)
            result['face_quality'] = quality

            if hasattr(encoding, 'tolist'):
                result['embedding'] = encoding.tolist()
            else:
                result['embedding'] = encoding.tolist() if hasattr(encoding, 'tolist') else list(encoding)

            if result['recognized']:
                confidence = result.get('confidence', 0)
                result['access'] = 'granted'
                nivel_desc = "Administrador" if result['person']['nivel_seguranca'] == 0 else f"Nível {result['person']['nivel_seguranca']}"
                result['message'] = f"Acesso permitido para {result['person']['nome']} ({nivel_desc}) - Confiança: {confidence:.1%}"

                db.registrar_acesso(
                    result['person']['id'], 
                    'entrada', 
                    f'Acesso permitido - {nivel_desc} - Confiança: {confidence:.1%}, Distância: {result.get("distance", 0):.4f}'
                )
                
                logger.info(f"✅ ACESSO PERMITIDO: {result['person']['nome']} ({nivel_desc}) "
                           f"(Confiança: {confidence:.1%}, "
                           f"Distância: {result.get('distance', 0):.4f})")
                           
            else:
                result['access'] = 'denied'
                error_msg = result.get('error', result.get('message', 'Pessoa não reconhecida'))
                result['message'] = f'Acesso negado - {error_msg}'

                db.registrar_acesso(
                    None, 
                    'tentativa_falha', 
                    f'Falha no reconhecimento: {error_msg}, Distância mais próxima: {result.get("closest_distance", 0):.4f}'
                )
                
                logger.warning(f"❌ ACESSO NEGADO: {error_msg} "
                              f"(Distância: {result.get('closest_distance', 0):.4f})")
            
            processing_time = time.time() - start_time
            result['processing_time'] = round(processing_time, 2)
                
            return jsonify(result)
            
        except Exception as e:
            logger.error(f"❌ Erro no reconhecimento facial: {e}")
            return jsonify({'error': str(e)}), 500
        
        finally:
            if os.path.exists(filepath):
                os.remove(filepath)
    
    @app.route('/face/system_info')
    def face_system_info():
        system_status = face_system.get_system_status()
        return jsonify({
            'threshold': system_status['threshold'],
            'min_confidence': system_status['min_confidence'],
            'status': 'operational',
            'system_status': system_status
        })
    
    @app.route('/face/register', methods=['POST'])
    def face_register():
        start_time = time.time()
        
        if 'file' not in request.files:
            return jsonify({'error': 'Nenhum arquivo enviado'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'Nome de arquivo vazio'}), 400

        nome = request.form.get('nome', 'Usuário Sem Nome')
        email = request.form.get('email', '')

        nivel_seguranca_input = request.form.get('nivel_seguranca', '1')
        try:
            nivel_seguranca = int(nivel_seguranca_input)
            if nivel_seguranca not in [0, 1, 2, 3]:
                return jsonify({'error': 'Nível de segurança inválido. Use: 0 (Admin), 1, 2 ou 3'}), 400
        except ValueError:
            return jsonify({'error': 'Nível de segurança deve ser um número: 0 (Admin), 1, 2 ou 3'}), 400

        filename = secure_filename(file.filename)
        filepath = os.path.join('data/uploads', filename)
        file.save(filepath)

        try:
            logger.info(f"🔄 Iniciando cadastro para: {nome} (Nível: {nivel_seguranca})")

            face_system.load_known_faces()

            encoding, qualidade = face_system.extract_face_encoding(filepath, for_cadastro=True)
        
            if not encoding:
                return jsonify({
                    'error': 'Nenhum rosto detectado na imagem ou qualidade insuficiente',
                    'quality': qualidade
                }), 400

            if qualidade < 0.7: 
                return jsonify({
                    'error': f'Qualidade facial insuficiente para cadastro: {qualidade:.2f}',
                    'quality': qualidade,
                    'min_required': 0.7
                }), 400

            resultado_similar = face_system.find_similar_face(encoding)
            if resultado_similar.get('recognized', False):
                distancia = resultado_similar.get('distance', 0)
                if distancia < 0.5: 
                    return jsonify({
                        'error': f'Rosto muito similar a um já cadastrado: {resultado_similar["person"]["nome"]}',
                        'similar_to': resultado_similar['person']['nome'],
                        'distance': distancia,
                        'quality': qualidade
                    }), 400

            if hasattr(encoding, 'tolist'):
                encoding = encoding.tolist()

            if hasattr(qualidade, 'item'):
                qualidade = qualidade.item()
            else:
                qualidade = float(qualidade)

            embedding_str = '[' + ','.join(str(x) for x in encoding) + ']'
        
            with db.connection.cursor() as cur:
                cur.execute("""
                    INSERT INTO pessoas (nome, email, nivel_seguranca)
                    VALUES (%s, %s, %s)
                    RETURNING id
                """, (nome, email, nivel_seguranca))
            
                pessoa_id = cur.fetchone()[0]

                cur.execute("""
                    INSERT INTO embeddings_faciais (pessoa_id, embedding, qualidade, origem)
                    VALUES (%s, %s::vector, %s, 'cadastro')
                """, (pessoa_id, embedding_str, qualidade))
            
                db.connection.commit()

                face_system.load_known_faces()

                nivel_desc = "Administrador" if nivel_seguranca == 0 else f"Nível {nivel_seguranca}"
                db.registrar_acesso(pessoa_id, 'cadastro', f'Cadastro de {nome} como {nivel_desc} - Qualidade: {qualidade:.2f}')

            processing_time = time.time() - start_time
            logger.info(f"✅ Cadastro concluído em {processing_time:.2f}s")

            nivel_descricao = "Administrador" if nivel_seguranca == 0 else f"Nível {nivel_seguranca}"
            
            return jsonify({
                'success': True,
                'message': f'Pessoa cadastrada com sucesso como {nivel_descricao}!',
                'pessoa_id': pessoa_id,
                'nome': nome,
                'nivel_seguranca': nivel_seguranca,
                'nivel_descricao': nivel_descricao,
                'qualidade_face': qualidade,
                'total_rostos': len(face_system.known_encodings)
            })
        
        except Exception as e:
            db.connection.rollback()
            logger.error(f"Erro no cadastro: {e}")
            return jsonify({'error': str(e)}), 500

        finally:
            if os.path.exists(filepath):
                os.remove(filepath)
    
    @app.route('/admin/cadastrar-admin', methods=['POST'])
    def cadastrar_admin():
        try:
            data = request.get_json()
            nome = data.get('nome')
            email = data.get('email', '')
            embedding = data.get('embedding')
            qualidade = data.get('qualidade', 0.9)
            
            if not nome or embedding is None:
                return jsonify({"status": "error", "message": "Dados incompletos"})

            with db.connection.cursor() as cur:
                cur.execute("""
                    INSERT INTO pessoas (nome, email, nivel_seguranca)
                    VALUES (%s, %s, 0)
                    RETURNING id
                """, (nome, email))
                
                pessoa_id = cur.fetchone()[0]

                if hasattr(embedding, 'tolist'):
                    embedding = embedding.tolist()
                embedding_str = '[' + ','.join(str(x) for x in embedding) + ']'
                
                cur.execute("""
                    INSERT INTO embeddings_faciais (pessoa_id, embedding, qualidade, origem)
                    VALUES (%s, %s::vector, %s, 'cadastro_admin')
                """, (pessoa_id, embedding_str, qualidade))
                
                db.connection.commit()

            face_system.load_known_faces()

            db.registrar_acesso(pessoa_id, 'cadastro_admin', f'Cadastro de administrador: {nome}')
            
            return jsonify({
                "status": "success",
                "message": "Administrador cadastrado com sucesso",
                "pessoa_id": pessoa_id,
                "nome": nome,
                "nivel_seguranca": 0
            })
            
        except Exception as e:
            db.connection.rollback()
            return jsonify({"status": "error", "message": str(e)})

    return app

if __name__ == '__main__':
    app = create_app()
    system_status = face_system.get_system_status()
    print("🚀 Iniciando servidor Flask - DEBUG MODE")
    print(f"📊 Embeddings carregados: {system_status['total_embeddings']}")
    print(f"👤 Pessoas cadastradas: {system_status['total_pessoas']}")
    print(f"🎯 Threshold: {system_status['threshold']}")
    print(f"✅ Confiança mínima: {system_status['min_confidence']:.1%}")

    for pessoa in system_status['pessoas_cadastradas']:
        nivel_desc = "👑 Admin" if pessoa['nivel_seguranca'] == 0 else f"🥉 Nível {pessoa['nivel_seguranca']}"
        print(f"   {nivel_desc} {pessoa['nome']} (ID: {pessoa['id']}) - {pessoa['total_embeddings']} embeddings")

    from werkzeug.serving import WSGIRequestHandler
    WSGIRequestHandler.protocol_version = "HTTP/1.1"
    
    app.run(host='0.0.0.0', port=5000, debug=app.config['DEBUG'])