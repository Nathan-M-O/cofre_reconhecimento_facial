import face_recognition
import numpy as np
import logging
from app.modules.database import db
import psycopg2
from psycopg2.extras import RealDictCursor
import time

logger = logging.getLogger(__name__)

class FaceRecognitionSystem:
    def __init__(self):
        self.threshold = 0.4
        self.min_confidence = 0.70
        self.known_encodings = []
        self.known_names = []
        self.known_ids = []
        self.known_levels = []
        self.known_embeddings_info = []
        self.known_encodings_np = None
        self.last_load_time = 0
        self.load_known_faces()
    
    def load_known_faces(self):
        try:
            current_time = time.time()
            if current_time - self.last_load_time < 300:
                return
                
            logger.info("🔄 Carregando rostos conhecidos...")
            
            if db.connection is None or db.connection.closed != 0:
                db.connect()
            
            with db.connection.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT p.id, p.nome, p.nivel_seguranca, e.embedding, e.qualidade, e.id as embedding_id
                    FROM pessoas p
                    JOIN embeddings_faciais e ON p.id = e.pessoa_id
                    WHERE e.qualidade > 0.7
                    ORDER BY e.qualidade DESC
                """)
                
                results = cur.fetchall()
                
                self.known_encodings = []
                self.known_names = []
                self.known_ids = []
                self.known_levels = []
                self.known_embeddings_info = []
                
                for row in results:
                    try:
                        embedding_str = row['embedding'].strip('[]')
                        embedding_array = np.fromstring(embedding_str, sep=',', dtype=np.float64)
                        
                        if len(embedding_array) != 128:
                            continue
                        
                        self.known_encodings.append(embedding_array)
                        self.known_names.append(row['nome'])
                        self.known_ids.append(row['id'])
                        self.known_levels.append(row['nivel_seguranca'])
                        self.known_embeddings_info.append({
                            'pessoa_id': row['id'],
                            'embedding_id': row['embedding_id'],
                            'nome': row['nome'],
                            'qualidade': row['qualidade']
                        })
                        
                    except Exception as e:
                        continue
                
                if self.known_encodings:
                    self.known_encodings_np = np.array(self.known_encodings)
                
                self.last_load_time = current_time
                logger.info(f"✅ Carregados {len(self.known_encodings)}")
                
        except Exception as e:
            logger.error(f"❌ Erro ao carregar rostos: {e}")
            self.known_encodings = []
            self.known_encodings_np = np.array([])
    
    def extract_face_encoding(self, image_path, for_cadastro=False):
        try:
            logger.info(f"🔍 Extraindo encoding de: {image_path}")
            start_time = time.time()
            
            image = face_recognition.load_image_file(image_path)

            face_locations = face_recognition.face_locations(image, model="hog")
            
            if len(face_locations) == 0:
                logger.info("🔁 Tentando detecção CNN (fallback)...")
                face_locations = face_recognition.face_locations(image, model="cnn")
            
            logger.info(f"📍 Rostos detectados: {len(face_locations)}")
            
            if len(face_locations) == 0:
                return None, 0.0

            if for_cadastro and len(face_locations) > 1:
                logger.warning("⚠️ Múltiplos rostos detectados no cadastro")
                return None, 0.0
            
            if len(face_locations) > 1:
                face_sizes = [(bottom - top) * (right - left) for (top, right, bottom, left) in face_locations]
                largest_face_index = face_sizes.index(max(face_sizes))
                face_location = [face_locations[largest_face_index]]
            else:
                face_location = [face_locations[0]]

            face_encodings = face_recognition.face_encodings(
                image, 
                face_location, 
                num_jitters=2,     
                model="large"        
            )
            
            if not face_encodings:
                return None, 0.0
            
            face_encoding = face_encodings[0]
            extraction_time = time.time() - start_time
            
            quality = self.calculate_face_quality(face_encoding, image, face_location[0])
            
            logger.info(f"✅ Encoding extraído em {extraction_time:.2f}s com qualidade: {quality:.2f}")
            return face_encoding, quality
            
        except Exception as e:
            logger.error(f"❌ Erro ao extrair encoding: {e}")
            return None, 0.0
    
    def calculate_face_quality(self, encoding, image, face_location):
        try:
            if np.any(np.isnan(encoding)) or np.any(np.isinf(encoding)):
                return 0.1
            
            magnitude = np.linalg.norm(encoding)
            if magnitude < 0.5 or magnitude > 2.0:
                return 0.2
            
            top, right, bottom, left = face_location
            face_height = bottom - top
            face_width = right - left
            image_height, image_width = image.shape[:2]
            
            face_area_ratio = (face_height * face_width) / (image_height * image_width)
            if face_area_ratio < 0.15:
                return 0.3
            elif face_area_ratio > 0.6:
                return 0.4
            
            face_region = image[top:bottom, left:right]
            brightness = np.mean(face_region)
            if 50 <= brightness <= 200:
                return 0.8
            else:
                return 0.6
            
        except Exception as e:
            return 0.3
    
    def find_similar_face(self, unknown_encoding):
        try:
            start_time = time.time()
            logger.info(f"🔍 Buscando entre {len(self.known_encodings)} embeddings")
            
            if not self.known_encodings or self.known_encodings_np is None:
                return {'recognized': False, 'error': 'Nenhum rosto cadastrado'}
            
            quality_ok, quality_msg = self.verify_face_quality(unknown_encoding)
            if not quality_ok:
                return {'recognized': False, 'error': quality_msg}
            
            distances = face_recognition.face_distance(self.known_encodings_np, unknown_encoding)
            
            best_match_idx = np.argmin(distances)
            best_distance = distances[best_match_idx]
            best_confidence = 1 - best_distance
            
            best_match = {
                'name': self.known_names[best_match_idx],
                'person_id': self.known_ids[best_match_idx],
                'distance': best_distance,
                'confidence': best_confidence
            }
            
            search_time = time.time() - start_time
            logger.info(f"🔍 Busca concluída em {search_time:.2f}s")
            logger.info(f"🎯 {best_match['name']} | Dist: {best_distance:.4f} | Conf: {best_confidence:.1%}")

            if best_distance <= self.threshold and best_confidence >= self.min_confidence:
                logger.info(f"✅ RECONHECIDO: {best_match['name']}")
                
                try:
                    with db.connection.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute("""
                            SELECT p.id, p.nome, p.nivel_seguranca, p.email
                            FROM pessoas p WHERE p.id = %s
                        """, (best_match['person_id'],))
                        person_data = cur.fetchone()
                    
                    if person_data:
                        return {
                            'recognized': True,
                            'person': dict(person_data),
                            'confidence': round(best_confidence, 4),
                            'distance': round(best_distance, 4),
                            'processing_time': round(search_time, 2)
                        }
                except Exception as e:
                    logger.error(f"Erro ao buscar dados: {e}")
            
            return {
                'recognized': False,
                'closest_distance': round(best_distance, 4),
                'closest_confidence': round(best_confidence, 4),
                'closest_name': best_match['name'],
                'message': f'Melhor match: {best_match["name"]} (Dist: {best_distance:.4f}, Conf: {best_confidence:.1%})'
            }
            
        except Exception as e:
            logger.error(f"❌ Erro no reconhecimento: {e}")
            return {'recognized': False, 'error': str(e)}
    
    def verify_face_quality(self, encoding):
        try:
            if np.any(np.isnan(encoding)) or np.any(np.isinf(encoding)):
                return False, "Encoding inválido"
            
            magnitude = np.linalg.norm(encoding)
            if magnitude < 0.5 or magnitude > 2.0:
                return False, f"Magnitude inválida: {magnitude:.4f}"
            
            return True, "Encoding válido"
        except Exception as e:
            return False, f"Erro na verificação: {str(e)}"
    
    def get_system_status(self):
        unique_people = {}
        for info in self.known_embeddings_info:
            if info['pessoa_id'] not in unique_people:
                unique_people[info['pessoa_id']] = {
                    'nome': info['nome'],
                    'embeddings': []
                }
            unique_people[info['pessoa_id']]['embeddings'].append(info['embedding_id'])
        
        return {
            'total_embeddings': len(self.known_encodings),
            'total_pessoas': len(unique_people),
            'threshold': self.threshold,
            'min_confidence': self.min_confidence,
            'last_load_time': self.last_load_time,
            'optimized': True,
            'pessoas_cadastradas': [
                {
                    'id': pessoa_id,
                    'nome': info['nome'],
                    'total_embeddings': len(info['embeddings'])
                }
                for pessoa_id, info in unique_people.items()
            ]
        }
    
    def preload_for_performance(self):
        self.load_known_faces()

face_system = FaceRecognitionSystem()