import psycopg2
from psycopg2.extras import RealDictCursor
import json
from app.config import config
import logging
from flask import request

logger = logging.getLogger(__name__)

NIVEIS_SEGURANCA = {
    0: "Administração do Sistema",
    1: "Acesso Técnico",
    2: "Acesso Executivo", 
    3: "Acesso Ministerial"
}

class Database:
    def __init__(self):
        self.connection = None
        self.connect()
    
    def connect(self):
        try:
            self.connection = psycopg2.connect(
                host=config.DB_HOST,
                port=config.DB_PORT,
                database=config.DB_NAME,
                user=config.DB_USER,
                password=config.DB_PASSWORD
            )
            logger.info("✅ Conectado ao PostgreSQL com sucesso!")
            
            with self.connection.cursor() as cur:
                cur.execute("SELECT version();")
                version = cur.fetchone()
                logger.info(f"📊 PostgreSQL Version: {version[0]}")
                
        except Exception as e:
            logger.error(f"❌ Erro ao conectar com PostgreSQL: {e}")
            self.connection = None
    
    def test_connection(self):
        if not self.connection:
            return {"status": "error", "message": "Sem conexão"}
        
        try:
            with self.connection.cursor() as cur:
                cur.execute("SELECT 1 as test;")
                result = cur.fetchone()
                return {"status": "success", "data": result}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def get_tables(self):
        if not self.connection:
            return {"status": "error", "message": "Sem conexão"}
        
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public'
                    ORDER BY table_name;
                """)
                tables = cur.fetchall()
                return {"status": "success", "data": tables}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def verificar_admin(self, embedding, threshold=0.4):
        try:
            if hasattr(embedding, 'tolist'):
                embedding = embedding.tolist()
            embedding_str = '[' + ','.join(str(x) for x in embedding) + ']'
            
            with self.connection.cursor() as cur:
                cur.execute("""
                    SELECT p.id, p.nome, p.nivel_seguranca, e.embedding <=> %s::vector as distancia
                    FROM pessoas p
                    JOIN embeddings_faciais e ON p.id = e.pessoa_id
                    WHERE p.nivel_seguranca = 0
                    ORDER BY distancia ASC
                    LIMIT 1
                """, (embedding_str,))
                
                result = cur.fetchone()
                
                if result and result[3] <= threshold:
                    return True, result[0]
                else:
                    return False, None
                    
        except Exception as e:
            logger.error(f"Erro ao verificar admin: {e}")
            return False, None
    
    def cadastrar_pessoa(self, nome, nivel_seguranca=1):
        try:
            if nivel_seguranca not in [0, 1, 2, 3]:
                nivel_seguranca = 1
                
            with self.connection.cursor() as cur:
                cur.execute("""
                    INSERT INTO pessoas (nome, nivel_seguranca)
                    VALUES (%s, %s)
                    RETURNING id
                """, (nome, nivel_seguranca))
                
                pessoa_id = cur.fetchone()[0]
                self.connection.commit()
                return pessoa_id
                
        except Exception as e:
            self.connection.rollback()
            logger.error(f"Erro ao cadastrar pessoa: {e}")
            return None
    
    def atualizar_nivel_seguranca(self, pessoa_id, novo_nivel):
        try:
            if novo_nivel not in [0, 1, 2, 3]:
                logger.error(f"Nível de segurança inválido: {novo_nivel}")
                return False
                
            with self.connection.cursor() as cur:
                cur.execute("""
                    UPDATE pessoas 
                    SET nivel_seguranca = %s
                    WHERE id = %s
                """, (novo_nivel, pessoa_id))
                
                self.connection.commit()
                return cur.rowcount > 0
                
        except Exception as e:
            self.connection.rollback()
            logger.error(f"Erro ao atualizar nível de segurança: {e}")
            return False
    
    def buscar_pessoa_por_nome(self, nome):
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT id, nome, nivel_seguranca
                    FROM pessoas 
                    WHERE nome ILIKE %s
                """, (f'%{nome}%',))
                
                pessoas = cur.fetchall()
                return [dict(pessoa) for pessoa in pessoas]
                
        except Exception as e:
            logger.error(f"Erro ao buscar pessoa: {e}")
            return []
    
    def listar_administradores(self):
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT id, nome, nivel_seguranca
                    FROM pessoas 
                    WHERE nivel_seguranca = 0
                    ORDER BY nome
                """)
                
                admins = cur.fetchall()
                return [dict(admin) for admin in admins]
                
        except Exception as e:
            logger.error(f"Erro ao listar administradores: {e}")
            return []
    
    def listar_todos_usuarios(self):
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT id, nome, email, nivel_seguranca, created_at
                    FROM pessoas 
                    ORDER BY nome
                """)
                
                usuarios = cur.fetchall()
                return [dict(usuario) for usuario in usuarios]
                
        except Exception as e:
            logger.error(f"Erro ao listar usuários: {e}")
            return []
    
    def excluir_pessoa(self, pessoa_id):
        try:
            with self.connection.cursor() as cur:
                cur.execute("DELETE FROM embeddings_faciais WHERE pessoa_id = %s", (pessoa_id,))

                cur.execute("UPDATE registros_acesso SET pessoa_id = NULL WHERE pessoa_id = %s", (pessoa_id,))

                cur.execute("DELETE FROM pessoas WHERE id = %s", (pessoa_id,))
                
                self.connection.commit()
                return cur.rowcount > 0
                
        except Exception as e:
            self.connection.rollback()
            logger.error(f"Erro ao excluir pessoa: {e}")
            return False
    
    def listar_registros_acesso(self, limite=100):
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT 
                        ra.id,
                        ra.pessoa_id,
                        p.nome as pessoa_nome,
                        ra.tipo_acesso,
                        ra.data_hora,
                        ra.detalhes,
                        ra.ip_address,
                        ra.user_agent
                    FROM registros_acesso ra
                    LEFT JOIN pessoas p ON ra.pessoa_id = p.id
                    ORDER BY ra.data_hora DESC
                    LIMIT %s
                """, (limite,))
                
                registros = cur.fetchall()
                return [dict(registro) for registro in registros]
                
        except Exception as e:
            logger.error(f"Erro ao listar registros de acesso: {e}")
            return []
    
    def registrar_acesso(self, pessoa_id, tipo_acesso, detalhes=""):
        try:
            with self.connection.cursor() as cur:
                cur.execute("""
                    INSERT INTO registros_acesso 
                    (pessoa_id, tipo_acesso, detalhes, ip_address)
                    VALUES (%s, %s, %s, %s)
                """, (pessoa_id, tipo_acesso, detalhes, request.remote_addr if 'request' in globals() else None))
                
                self.connection.commit()
                return True
                
        except Exception as e:
            logger.error(f"Erro ao registrar acesso: {e}")
            return False
        
    def register_face(self, pessoa_id, embedding, qualidade):
        try:
            if hasattr(embedding, 'tolist'):
                embedding = embedding.tolist()
            embedding_str = '[' + ','.join(str(x) for x in embedding) + ']'
            
            if hasattr(qualidade, 'item'):
                qualidade = qualidade.item()
            else:
                qualidade = float(qualidade)
            
            with self.connection.cursor() as cur:
                cur.execute("""
                    INSERT INTO embeddings_faciais 
                    (pessoa_id, embedding, qualidade, origem)
                    VALUES (%s, %s::vector, %s, 'cadastro')
                """, (pessoa_id, embedding_str, qualidade))
            
                self.connection.commit()
            return True
        except Exception as e:
            self.connection.rollback()
            logger.error(f"Erro ao registrar face: {e}")
            return False

    def listar_arquivos_cofre(self, nivel_usuario):
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT 
                        ca.*,
                        cs.nome as setor_nome,
                        cs.descricao as setor_descricao,
                        p.nome as upload_por
                    FROM cofre_arquivos ca
                    JOIN setores_cofre cs ON ca.setor_id = cs.id
                    LEFT JOIN pessoas p ON ca.pessoa_id = p.id
                    WHERE ca.ativo = true 
                    AND ca.nivel_requerido <= %s
                    ORDER BY cs.nome, ca.nome_arquivo
                """, (nivel_usuario,))
                
                arquivos = cur.fetchall()
                return [dict(arquivo) for arquivo in arquivos]
                
        except Exception as e:
            logger.error(f"Erro ao listar arquivos do cofre: {e}")
            return []

    def listar_setores_cofre(self):
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM setores_cofre
                    WHERE ativo = true 
                    ORDER BY nome
                """)
                
                setores = cur.fetchall()
                return [dict(setor) for setor in setores]
                
        except Exception as e:
            logger.error(f"Erro ao listar setores do cofre: {e}")
            return []

    def obter_arquivo_por_id(self, arquivo_id):
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM cofre_arquivos 
                    WHERE id = %s AND ativo = true
                """, (arquivo_id,))
                
                arquivo = cur.fetchone()
                return dict(arquivo) if arquivo else None
                
        except Exception as e:
            logger.error(f"Erro ao obter arquivo: {e}")
            return None

    def buscar_pessoa_por_nome_exato(self, nome):
        try:
            with self.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT id, nome, nivel_seguranca
                    FROM pessoas 
                    WHERE nome = %s
                """, (nome,))
                
                pessoa = cur.fetchone()
                return dict(pessoa) if pessoa else None
                
        except Exception as e:
            logger.error(f"Erro ao buscar pessoa por nome exato: {e}")
            return None

db = Database()