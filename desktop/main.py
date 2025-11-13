import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import os
from PIL import Image, ImageTk
import cv2
import requests
import json
import base64
from datetime import datetime
import numpy as np

class FaceAPIClient:
    def __init__(self, base_url="http://localhost:5000"):
        self.base_url = base_url
    
    def test_connection(self):
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def register_face(self, image_path, nome, email="", nivel_seguranca=1):
        try:
            with open(image_path, 'rb') as file:
                files = {'file': file}
                data = {
                    'nome': nome,
                    'email': email,
                    'nivel_seguranca': nivel_seguranca
                }
                response = requests.post(
                    f"{self.base_url}/face/register",
                    files=files,
                    data=data,
                    timeout=30
                )
            return response.json()
        except Exception as e:
            return {'error': str(e)}
    
    def recognize_face(self, image_path):
        try:
            with open(image_path, 'rb') as file:
                files = {'file': file}
                response = requests.post(
                    f"{self.base_url}/face/recognize",
                    files=files,
                    timeout=30
                )
            return response.json()
        except Exception as e:
            return {'error': str(e)}

class FacialDesktopApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Sistema Cofre Facial")
        self.root.geometry("1000x700")
        self.root.state('zoomed')
        
        self.api_client = FaceAPIClient()
        self.camera_active = False
        self.cap = None
        self.current_embedding = None
        self.destino_apos_verificacao = None
        self.usuario_atual = None
        self.nivel_usuario_atual = None
        self.pessoa_id_atual = None
        
        self.main_frame = ttk.Frame(root)
        self.access_frame = ttk.Frame(root) 
        self.register_frame = ttk.Frame(root)
        self.config_frame = ttk.Frame(root)
        self.admin_verify_frame = ttk.Frame(root)
        self.cofre_frame = ttk.Frame(root)
        
        self.setup_styles()
        self.setup_main_frame()
        self.setup_access_frame()
        self.setup_register_frame()
        self.setup_config_frame()
        self.setup_admin_verify_frame()
        self.setup_cofre_frame()
        
        self.show_frame("main")
        self.check_api_connection()
    
    def show_frame(self, frame_name):
        self.main_frame.pack_forget()
        self.access_frame.pack_forget()
        self.register_frame.pack_forget()
        self.config_frame.pack_forget()
        self.admin_verify_frame.pack_forget()
        self.cofre_frame.pack_forget()
        
        if self.camera_active:
            self.stop_camera()
        
        if frame_name == "main":
            self.main_frame.pack(fill=tk.BOTH, expand=True)
        elif frame_name == "access":
            self.access_frame.pack(fill=tk.BOTH, expand=True)
            self.root.after(500, self.start_camera)
        elif frame_name == "register":
            self.register_frame.pack(fill=tk.BOTH, expand=True)
            self.root.after(500, self.start_camera)
        elif frame_name == "config":
            self.config_frame.pack(fill=tk.BOTH, expand=True)
        elif frame_name == "admin_verify":
            self.admin_verify_frame.pack(fill=tk.BOTH, expand=True)
            self.clear_verify_status()
            self.root.after(500, self.start_camera)
        elif frame_name == "cofre":
            self.cofre_frame.pack(fill=tk.BOTH, expand=True)
            self.carregar_arquivos_cofre()
    
    def clear_verify_status(self):
        self.verify_status.config(state=tk.NORMAL)
        self.verify_status.delete(1.0, tk.END)
        self.verify_status.insert(tk.END, "🔒 VERIFICAÇÃO DE ADMINISTRADOR\n")
        self.verify_status.insert(tk.END, "="*50 + "\n")
        self.verify_status.insert(tk.END, "🟡 Aguardando início da verificação...\n\n")
        self.verify_status.insert(tk.END, "INSTRUÇÕES:\n")
        self.verify_status.insert(tk.END, "1. 🎥 Clique em 'INICIAR CÂMERA'\n")
        self.verify_status.insert(tk.END, "2. 👤 Posicione seu rosto na câmera\n")
        self.verify_status.insert(tk.END, "3. 🔍 Clique em 'VERIFICAR ADMIN'\n")
        self.verify_status.insert(tk.END, "4. ✅ Aguarde o resultado\n\n")
        self.verify_status.insert(tk.END, "APENAS administradores (nível 0) podem:\n")
        self.verify_status.insert(tk.END, "• Cadastrar novos usuários\n")
        self.verify_status.insert(tk.END, "• Acessar configurações do sistema\n")
        self.verify_status.config(state=tk.DISABLED)
    
    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        
        style.configure('Title.TLabel', 
                       background='#2c3e50', 
                       foreground='#ecf0f1',
                       font=('Arial', 24, 'bold'))
        
        style.configure('Subtitle.TLabel',
                       background='#2c3e50',
                       foreground='#bdc3c7', 
                       font=('Arial', 14))
        
        style.configure('Menu.TFrame',
                       background='#34495e')
    
    def setup_main_frame(self):
        self.main_frame.configure(style='Menu.TFrame')
        
        header_frame = ttk.Frame(self.main_frame, style='Menu.TFrame')
        header_frame.pack(fill=tk.X, pady=50)
        
        title_label = ttk.Label(header_frame, 
                               text="🔒 COFRE DE DADOS AMBIENTAIS - ACESSO", 
                               style='Title.TLabel')
        title_label.pack(pady=10)
        
        subtitle_label = ttk.Label(header_frame,
                                  text="Sistema de segurança com reconhecimento facial",
                                  style='Subtitle.TLabel')
        subtitle_label.pack()
        
        self.status_label = ttk.Label(header_frame,
                                     text="🟡 Verificando conexão com o servidor...",
                                     style='Subtitle.TLabel')
        self.status_label.pack(pady=20)
        
        menu_frame = ttk.Frame(self.main_frame, style='Menu.TFrame')
        menu_frame.pack(expand=True)
        
        access_btn = tk.Button(menu_frame,
                              text="🚪 ACESSAR COFRE\nReconhecimento Facial",
                              command=lambda: self.show_frame("access"),
                              font=('Arial', 14, 'bold'),
                              bg='#27ae60',
                              fg='white',
                              width=25,
                              height=3,
                              relief='raised',
                              bd=3)
        access_btn.pack(pady=15)
        
        register_btn = tk.Button(menu_frame,
                                text="👤 CADASTRAR USUÁRIO\nÁrea Administrativa",
                                command=lambda: self.access_admin_verification("register"),
                                font=('Arial', 14, 'bold'),
                                bg='#e67e22',
                                fg='white',
                                width=25,
                                height=3,
                                relief='raised',
                                bd=3)
        register_btn.pack(pady=15)
        
        config_btn = tk.Button(menu_frame,
                              text="⚙️ CONFIGURAÇÕES\nGerenciamento do Sistema",
                              command=lambda: self.access_admin_verification("config"),
                              font=('Arial', 14, 'bold'),
                              bg='#3498db',
                              fg='white',
                              width=25,
                              height=3,
                              relief='raised',
                              bd=3)
        config_btn.pack(pady=15)
        
        footer_frame = ttk.Frame(self.main_frame, style='Menu.TFrame')
        footer_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=20)
    
    def setup_admin_verify_frame(self):
        header_frame = ttk.Frame(self.admin_verify_frame)
        header_frame.pack(fill=tk.X, pady=20)
        
        back_btn = tk.Button(header_frame,
                           text="← Voltar ao Menu",
                           command=lambda: self.show_frame("main"),
                           font=('Arial', 10, 'bold'),
                           bg='#34495e',
                           fg='white',
                           width=15,
                           height=1)
        back_btn.pack(side=tk.LEFT, padx=20)
        
        self.verify_title = ttk.Label(header_frame,
                                    text="🔒 VERIFICAÇÃO DE ADMINISTRADOR",
                                    font=('Arial', 18, 'bold'))
        self.verify_title.pack(expand=True, pady=10)
        
        main_frame = ttk.Frame(self.admin_verify_frame)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        left_frame = tk.LabelFrame(main_frame, text="📷 CÂMERA - Reconhecer Administrador", 
                                 padx=15, pady=15, font=('Arial', 12, 'bold'), bg='white')
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)
        
        self.camera_canvas_verify = tk.Canvas(left_frame, width=640, height=480, bg="black", 
                                            highlightthickness=2, highlightbackground="#3498db")
        self.camera_canvas_verify.pack(pady=15)
        
        controls_frame = ttk.Frame(left_frame)
        controls_frame.pack(pady=15)
        
        self.start_btn_verify = tk.Button(controls_frame, text="🎥 INICIAR CÂMERA", 
                                  command=self.toggle_camera,
                                  font=('Arial', 12, 'bold'),
                                  bg="#3498db", fg="white",
                                  width=20, height=2)
        self.start_btn_verify.pack(side=tk.LEFT, padx=10)
        
        self.verify_btn = tk.Button(controls_frame, text="🔍 VERIFICAR ADMIN", 
                                      command=self.verify_admin,
                                      state=tk.DISABLED,
                                      font=('Arial', 12, 'bold'),
                                      bg="#e74c3c", fg="white",
                                      width=20, height=2)
        self.verify_btn.pack(side=tk.LEFT, padx=10)
        
        right_frame = tk.LabelFrame(main_frame, text="📊 STATUS DA VERIFICAÇÃO", padx=15, pady=15, 
                                  font=('Arial', 12, 'bold'), bg='white')
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10)
        
        status_container = ttk.Frame(right_frame)
        status_container.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(status_container)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.verify_status = tk.Text(status_container, height=25, font=('Consolas', 11), wrap=tk.WORD, yscrollcommand=scrollbar.set)
        self.verify_status.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.verify_status.yview)
    
    def access_admin_verification(self, destino):
        self.destino_apos_verificacao = destino
        self.show_frame("admin_verify")
    
    def verify_admin(self):
        if not self.camera_active:
            messagebox.showwarning("Aviso", "Câmera não está ativa!")
            return
        
        def verify_thread():
            self.verify_status.config(state=tk.NORMAL)
            self.verify_status.insert(tk.END, "\n🔄 Iniciando verificação...\n")
            self.verify_status.see(tk.END)
            self.verify_status.config(state=tk.DISABLED)
            
            photo_path = self.capture_photo()
            if not photo_path:
                self.verify_status.config(state=tk.NORMAL)
                self.verify_status.insert(tk.END, "❌ Erro: Não foi possível capturar foto!\n")
                self.verify_status.see(tk.END)
                self.verify_status.config(state=tk.DISABLED)
                return
            
            try:
                self.verify_status.config(state=tk.NORMAL)
                self.verify_status.insert(tk.END, "📸 Foto capturada com sucesso\n")
                self.verify_status.insert(tk.END, "🔄 Processando reconhecimento facial...\n")
                self.verify_status.see(tk.END)
                self.verify_status.config(state=tk.DISABLED)
                
                with open(photo_path, 'rb') as file:
                    files = {'file': file}
                    response = requests.post(
                        f"{self.api_client.base_url}/face/recognize",
                        files=files,
                        timeout=30
                    )
                
                recognize_result = response.json()
                
                if recognize_result.get('recognized'):
                    self.verify_status.config(state=tk.NORMAL)
                    self.verify_status.insert(tk.END, f"✅ Rosto reconhecido: {recognize_result['person']['nome']}\n")
                    self.verify_status.see(tk.END)
                    self.verify_status.config(state=tk.DISABLED)
                    
                    embedding = recognize_result.get('embedding')
                    
                    if embedding:
                        self.verify_status.config(state=tk.NORMAL)
                        self.verify_status.insert(tk.END, "🔍 Verificando privilégios de administrador...\n")
                        self.verify_status.see(tk.END)
                        self.verify_status.config(state=tk.DISABLED)
                        
                        admin_response = requests.post(
                            f"{self.api_client.base_url}/verificar-admin",
                            json={"embedding": embedding},
                            timeout=10
                        )
                        
                        admin_result = admin_response.json()
                        
                        if admin_result.get('is_admin'):
                            self.verify_status.config(state=tk.NORMAL)
                            self.verify_status.insert(tk.END, "✅ ✅ ADMINISTRADOR VERIFICADO COM SUCESSO!\n")
                            self.verify_status.see(tk.END)
                            self.verify_status.config(state=tk.DISABLED)
                            
                            self.root.after(0, lambda: self.admin_verified_success())
                        else:
                            self.verify_status.config(state=tk.NORMAL)
                            self.verify_status.insert(tk.END, "❌ Acesso negado: Você não é administrador!\n")
                            self.verify_status.see(tk.END)
                            self.verify_status.config(state=tk.DISABLED)
                            
                            self.root.after(0, lambda: self.admin_verified_fail("Acesso negado: Você não é administrador!"))
                    else:
                        self.verify_status.config(state=tk.NORMAL)
                        self.verify_status.insert(tk.END, "⚠️  Embedding não retornado, usando método alternativo...\n")
                        self.verify_status.see(tk.END)
                        self.verify_status.config(state=tk.DISABLED)
                        
                        pessoa_id = recognize_result['person']['id']
                        
                        pessoa_response = requests.get(
                            f"{self.api_client.base_url}/buscar-pessoa?nome={recognize_result['person']['nome']}",
                            timeout=10
                        )
                        
                        pessoa_result = pessoa_response.json()
                        
                        if pessoa_result['status'] == 'success' and pessoa_result['pessoas']:
                            pessoa_data = pessoa_result['pessoas'][0]
                            if pessoa_data['nivel_seguranca'] == 0:
                                self.verify_status.config(state=tk.NORMAL)
                                self.verify_status.insert(tk.END, "✅ ✅ ADMINISTRADOR VERIFICADO COM SUCESSO! (Método alternativo)\n")
                                self.verify_status.see(tk.END)
                                self.verify_status.config(state=tk.DISABLED)
                                
                                self.root.after(0, lambda: self.admin_verified_success())
                            else:
                                self.verify_status.config(state=tk.NORMAL)
                                self.verify_status.insert(tk.END, "❌ Acesso negado: Você não é administrador! (Método alternativo)\n")
                                self.verify_status.see(tk.END)
                                self.verify_status.config(state=tk.DISABLED)
                                
                                self.root.after(0, lambda: self.admin_verified_fail("Acesso negado: Você não é administrador!"))
                        else:
                            self.verify_status.config(state=tk.NORMAL)
                            self.verify_status.insert(tk.END, "❌ Erro: Não foi possível verificar o nível de acesso!\n")
                            self.verify_status.see(tk.END)
                            self.verify_status.config(state=tk.DISABLED)
                            
                            self.root.after(0, lambda: self.admin_verified_fail("Erro técnico: Não foi possível verificar o nível de acesso!"))
                else:
                    self.verify_status.config(state=tk.NORMAL)
                    self.verify_status.insert(tk.END, "❌ Usuário não reconhecido no sistema!\n")
                    self.verify_status.see(tk.END)
                    self.verify_status.config(state=tk.DISABLED)
                    
                    self.root.after(0, lambda: self.admin_verified_fail("Usuário não reconhecido no sistema!"))
                    
            except Exception as e:
                self.verify_status.config(state=tk.NORMAL)
                self.verify_status.insert(tk.END, f"❌ Erro na verificação: {str(e)}\n")
                self.verify_status.see(tk.END)
                self.verify_status.config(state=tk.DISABLED)
                
                self.root.after(0, lambda error=e: self.admin_verified_fail(f"Erro na verificação: {str(error)}"))
        
        threading.Thread(target=verify_thread, daemon=True).start()
    
    def verificar_vitalidade(self, frame):
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            blur = cv2.Laplacian(gray, cv2.CV_64F).var()
            brightness = np.mean(gray)
            contrast = np.std(gray)
            
            if blur > 800:
                return False, "Imagem muito nítida - possível foto"
                
            if contrast < 20:
                return False, "Contraste muito baixo - possível foto"
                
            return True, "Vitalidade OK"
            
        except Exception as e:
            return False, f"Erro na verificação: {str(e)}"
    
    def capture_photo_for_verification(self):
        if self.cap and self.camera_active:
            ret, frame = self.cap.read()
            if ret:
                vital, msg = self.verificar_vitalidade(frame)
                if not vital:
                    messagebox.showerror("Problema de Segurança", f"Não foi possível verificar vitalidade: {msg}")
                    return None
                
                if not os.path.exists("temp"):
                    os.makedirs("temp")
                
                save_path = "temp/verificacao_admin.jpg"
                cv2.imwrite(save_path, frame)
                return save_path
        return None
    
    def admin_verified_success(self):
        messagebox.showinfo("Sucesso", "Administrador verificado com sucesso!")
        
        if self.destino_apos_verificacao == "register":
            self.show_frame("register")
        elif self.destino_apos_verificacao == "config":
            self.show_frame("config")
    
    def admin_verified_fail(self, mensagem):
        messagebox.showerror("Falha na Verificação", mensagem)
    
    def setup_access_frame(self):
        header_frame = ttk.Frame(self.access_frame)
        header_frame.pack(fill=tk.X, pady=20)
        
        back_btn = tk.Button(header_frame,
                           text="← Voltar ao Menu",
                           command=lambda: self.show_frame("main"),
                           font=('Arial', 10, 'bold'),
                           bg='#34495e',
                           fg='white',
                           width=15,
                           height=1)
        back_btn.pack(side=tk.LEFT, padx=20)
        
        title_label = ttk.Label(header_frame,
                               text="🚪 ACESSAR COFRE - Reconhecimento Facial",
                               font=('Arial', 18, 'bold'))
        title_label.pack(expand=True, pady=10)
        
        main_frame = ttk.Frame(self.access_frame)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        left_frame = tk.LabelFrame(main_frame, text="📷 CÂMERA", padx=15, pady=15, font=('Arial', 12, 'bold'), bg='white')
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)
        
        self.camera_canvas_access = tk.Canvas(left_frame, width=640, height=480, bg="black", highlightthickness=2, highlightbackground="#3498db")
        self.camera_canvas_access.pack(pady=15)
        
        controls_frame = ttk.Frame(left_frame)
        controls_frame.pack(pady=15)
        
        self.start_btn_access = tk.Button(controls_frame, text="🎥 INICIAR CÂMERA", 
                                  command=self.toggle_camera,
                                  font=('Arial', 12, 'bold'),
                                  bg="#3498db", fg="white",
                                  width=20, height=2)
        self.start_btn_access.pack(side=tk.LEFT, padx=10)
        
        self.recognize_btn_access = tk.Button(controls_frame, text="🔍 RECONHECER", 
                                      command=self.recognize_face,
                                      state=tk.DISABLED,
                                      font=('Arial', 12, 'bold'),
                                      bg="#e74c3c", fg="white",
                                      width=20, height=2)
        self.recognize_btn_access.pack(side=tk.LEFT, padx=10)
        
        right_frame = tk.LabelFrame(main_frame, text="📊 RESULTADO DO ACESSO", padx=15, pady=15, font=('Arial', 12, 'bold'), bg='white')
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10)
        
        result_container = ttk.Frame(right_frame)
        result_container.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(result_container)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.result_text_access = tk.Text(result_container, height=20, font=('Consolas', 10), yscrollcommand=scrollbar.set)
        self.result_text_access.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.result_text_access.yview)
    
    def setup_register_frame(self):
        header_frame = ttk.Frame(self.register_frame)
        header_frame.pack(fill=tk.X, pady=20)
        
        back_btn = tk.Button(header_frame,
                           text="← Voltar ao Menu",
                           command=lambda: self.show_frame("main"),
                           font=('Arial', 10, 'bold'),
                           bg='#34495e',
                           fg='white',
                           width=15,
                           height=1)
        back_btn.pack(side=tk.LEFT, padx=20)
        
        title_label = ttk.Label(header_frame,
                               text="👤 CADASTRAR USUÁRIO - Área Administrativa",
                               font=('Arial', 18, 'bold'))
        title_label.pack(expand=True, pady=10)
        
        main_frame = ttk.Frame(self.register_frame)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        left_frame = tk.LabelFrame(main_frame, text="📷 CÂMERA", padx=15, pady=15, font=('Arial', 12, 'bold'), bg='white')
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)
        
        self.camera_canvas_register = tk.Canvas(left_frame, width=640, height=480, bg="black", highlightthickness=2, highlightbackground="#3498db")
        self.camera_canvas_register.pack(pady=15)
        
        controls_frame = ttk.Frame(left_frame)
        controls_frame.pack(pady=15)
        
        self.start_btn_register = tk.Button(controls_frame, text="🎥 INICIAR CÂMERA", 
                                  command=self.toggle_camera,
                                  font=('Arial', 12, 'bold'),
                                  bg="#3498db", fg="white",
                                  width=20, height=2)
        self.start_btn_register.pack(side=tk.LEFT, padx=10)
        
        self.capture_btn_register = tk.Button(controls_frame, text="📸 CAPTURAR FOTO", 
                                command=self.capture_photo, 
                                state=tk.DISABLED,
                                font=('Arial', 12, 'bold'),
                                bg="#2ecc71", fg="white",
                                width=20, height=2)
        self.capture_btn_register.pack(side=tk.LEFT, padx=10)
        
        right_frame = tk.LabelFrame(main_frame, text="📝 DADOS DO USUÁRIO", padx=15, pady=15, font=('Arial', 12, 'bold'), bg='white')
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10)
        
        form_frame = ttk.Frame(right_frame)
        form_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(form_frame, text="Nome completo:", font=('Arial', 11)).grid(row=0, column=0, sticky='w', pady=10)
        self.name_entry_register = ttk.Entry(form_frame, width=30, font=('Arial', 11))
        self.name_entry_register.grid(row=0, column=1, padx=10, pady=10, sticky='ew')
        
        ttk.Label(form_frame, text="Email:", font=('Arial', 11)).grid(row=1, column=0, sticky='w', pady=10)
        self.email_entry_register = ttk.Entry(form_frame, width=30, font=('Arial', 11))
        self.email_entry_register.grid(row=1, column=1, padx=10, pady=10, sticky='ew')
        
        ttk.Label(form_frame, text="Nível de segurança:", font=('Arial', 11)).grid(row=2, column=0, sticky='w', pady=10)
        
        self.level_combo_register = ttk.Combobox(form_frame, 
                                                values=[
                                                    '0 - Administrador do Sistema',
                                                    '1 - Acesso Técnico', 
                                                    '2 - Acesso Executivo', 
                                                    '3 - Acesso Ministerial'
                                                ], 
                                                state='readonly', 
                                                font=('Arial', 11))
        self.level_combo_register.set('1 - Acesso Técnico')
        self.level_combo_register.grid(row=2, column=1, padx=10, pady=10, sticky='ew')
        
        self.register_btn = tk.Button(right_frame, text="✅ CADASTRAR USUÁRIO", 
                            command=self.register_person,
                            font=('Arial', 12, 'bold'),
                            bg="#9b59b6", fg="white",
                            width=25, height=2)
        self.register_btn.pack(pady=20)
        
        result_frame = tk.LabelFrame(right_frame, text="📋 STATUS DO CADASTRO", padx=10, pady=10, font=('Arial', 11, 'bold'), bg='white')
        result_frame.pack(fill=tk.BOTH, expand=True)
        
        result_container = ttk.Frame(result_frame)
        result_container.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(result_container)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.result_text_register = tk.Text(result_container, height=8, font=('Consolas', 9), yscrollcommand=scrollbar.set)
        self.result_text_register.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.result_text_register.yview)
    
    def setup_config_frame(self):
        header_frame = ttk.Frame(self.config_frame)
        header_frame.pack(fill=tk.X, pady=20)
        
        back_btn = tk.Button(header_frame,
                           text="← Voltar ao Menu",
                           command=lambda: self.show_frame("main"),
                           font=('Arial', 10, 'bold'),
                           bg='#34495e',
                           fg='white',
                           width=15,
                           height=1)
        back_btn.pack(side=tk.LEFT, padx=20)
        
        title_label = ttk.Label(header_frame,
                               text="⚙️ CONFIGURAÇÕES DO SISTEMA - Área Administrativa",
                               font=('Arial', 18, 'bold'))
        title_label.pack(expand=True, pady=10)
        
        main_frame = ttk.Frame(self.config_frame)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        options_frame = tk.LabelFrame(main_frame, text="📋 OPÇÕES DE GERENCIAMENTO", padx=15, pady=15, font=('Arial', 12, 'bold'), bg='white')
        options_frame.pack(fill=tk.X, pady=10)
        
        users_btn = tk.Button(options_frame,
                             text="👥 GERENCIAR USUÁRIOS\nExcluir e visualizar usuários",
                             command=self.gerenciar_usuarios,
                             font=('Arial', 12, 'bold'),
                             bg='#e74c3c',
                             fg='white',
                             width=25,
                             height=2)
        users_btn.pack(side=tk.LEFT, padx=10, pady=10)
        
        audit_btn = tk.Button(options_frame,
                             text="📊 AUDITORIA DE ACESSO\nVisualizar registros do sistema",
                             command=self.visualizar_auditoria,
                             font=('Arial', 12, 'bold'),
                             bg='#9b59b6',
                             fg='white',
                             width=25,
                             height=2)
        audit_btn.pack(side=tk.LEFT, padx=10, pady=10)
        
        result_frame = tk.LabelFrame(main_frame, text="📋 RESULTADOS", padx=10, pady=10, font=('Arial', 11, 'bold'), bg='white')
        result_frame.pack(fill=tk.BOTH, expand=True)
        
        result_container = ttk.Frame(result_frame)
        result_container.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(result_container)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.result_text_config = tk.Text(result_container, height=15, font=('Consolas', 9), yscrollcommand=scrollbar.set)
        self.result_text_config.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.result_text_config.yview)
    
    def setup_cofre_frame(self):
        header_frame = ttk.Frame(self.cofre_frame)
        header_frame.pack(fill=tk.X, pady=10)
        
        back_btn = tk.Button(header_frame,
                           text="← Voltar ao Menu",
                           command=lambda: self.show_frame("main"),
                           font=('Arial', 10, 'bold'),
                           bg='#34495e',
                           fg='white',
                           width=15,
                           height=1)
        back_btn.pack(side=tk.LEFT, padx=20)
        
        title_label = ttk.Label(header_frame,
                               text="🔒 COFRE DE DADOS AMBIENTAIS - Arquivos Confidenciais",
                               font=('Arial', 18, 'bold'))
        title_label.pack(expand=True, pady=10)
        
        user_info_frame = ttk.Frame(header_frame)
        user_info_frame.pack(side=tk.RIGHT, padx=20)
        
        self.user_label = ttk.Label(user_info_frame,
                                   text=f"👤: {self.usuario_atual if self.usuario_atual else 'Não identificado'}",
                                   font=('Arial', 10, 'bold'),
                                   foreground='#2c3e50')
        self.user_label.pack()
        
        self.level_label = ttk.Label(user_info_frame,
                                    text=f"🎯 Nível: {self.nivel_usuario_atual if self.nivel_usuario_atual else 'N/A'}",
                                    font=('Arial', 9),
                                    foreground='#7f8c8d')
        self.level_label.pack()
        
        main_frame = ttk.Frame(self.cofre_frame)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        controls_frame = tk.LabelFrame(main_frame, text="📤 ADICIONAR ARQUIVO", 
                                     padx=10, pady=10, font=('Arial', 11, 'bold'), bg='white')
        controls_frame.pack(fill=tk.X, pady=(0, 10))
        
        upload_btn = tk.Button(controls_frame,
                             text="📎 UPLOAD DE ARQUIVO",
                             command=self.upload_arquivo,
                             font=('Arial', 10, 'bold'),
                             bg='#27ae60',
                             fg='white',
                             width=20,
                             height=1)
        upload_btn.pack(side=tk.LEFT, padx=10, pady=5)
        
        refresh_btn = tk.Button(controls_frame,
                              text="🔄 ATUALIZAR LISTA",
                              command=self.carregar_arquivos_cofre,
                              font=('Arial', 10, 'bold'),
                              bg='#3498db',
                              fg='white',
                              width=15,
                              height=1)
        refresh_btn.pack(side=tk.LEFT, padx=10, pady=5)
        
        files_frame = tk.LabelFrame(main_frame, text="📁 ARQUIVOS DO COFRE", 
                                  padx=10, pady=10, font=('Arial', 11, 'bold'), bg='white')
        files_frame.pack(fill=tk.BOTH, expand=True)
        
        columns = ('nome', 'setor', 'nivel', 'tipo', 'tamanho', 'data')
        self.tree_arquivos = ttk.Treeview(files_frame, columns=columns, show='headings', height=15)
        
        self.tree_arquivos.heading('nome', text='Nome do Arquivo')
        self.tree_arquivos.heading('setor', text='Setor')
        self.tree_arquivos.heading('nivel', text='Nível Req.')
        self.tree_arquivos.heading('tipo', text='Tipo')
        self.tree_arquivos.heading('tamanho', text='Tamanho')
        self.tree_arquivos.heading('data', text='Data Upload')
        
        self.tree_arquivos.column('nome', width=250)
        self.tree_arquivos.column('setor', width=150)
        self.tree_arquivos.column('nivel', width=80)
        self.tree_arquivos.column('tipo', width=80)
        self.tree_arquivos.column('tamanho', width=100)
        self.tree_arquivos.column('data', width=120)
        
        scrollbar = ttk.Scrollbar(files_frame, orient=tk.VERTICAL, command=self.tree_arquivos.yview)
        self.tree_arquivos.configure(yscrollcommand=scrollbar.set)
        
        self.tree_arquivos.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    def check_api_connection(self):
        def check():
            if self.api_client.test_connection():
                self.root.after(0, lambda: self.status_label.config(
                    text="✅ SERVIDOR CONECTADO - Sistema Online", 
                    foreground="green"
                ))
            else:
                self.root.after(0, lambda: self.status_label.config(
                    text="❌ SERVIDOR OFFLINE - Execute: python run.py", 
                    foreground="red"
                ))
        
        threading.Thread(target=check, daemon=True).start()
    
    def toggle_camera(self):
        if not self.camera_active:
            self.start_camera()
        else:
            self.stop_camera()
    
    def start_camera(self):
        for camera_index in [0, 1, 2]:
            self.cap = cv2.VideoCapture(camera_index)
            if self.cap.isOpened():
                break
        
        if self.cap and self.cap.isOpened():
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            
            self.camera_active = True
            
            self.start_btn_access.config(text="⏹️ PARAR CÂMERA", bg="#e74c3c")
            self.start_btn_register.config(text="⏹️ PARAR CÂMERA", bg="#e74c3c")
            self.start_btn_verify.config(text="⏹️ PARAR CÂMERA", bg="#e74c3c")
            self.recognize_btn_access.config(state=tk.NORMAL, bg="#c0392b")
            self.capture_btn_register.config(state=tk.NORMAL, bg="#f39c12")
            self.verify_btn.config(state=tk.NORMAL, bg="#c0392b")
            
            self.update_camera()
        else:
            messagebox.showerror("Erro", "Câmera não detectada")
    
    def stop_camera(self):
        self.camera_active = False
        if self.cap:
            self.cap.release()
            self.cap = None
        
        self.start_btn_access.config(text="🎥 INICIAR CÂMERA", bg="#3498db")
        self.start_btn_register.config(text="🎥 INICIAR CÂMERA", bg="#3498db")
        self.start_btn_verify.config(text="🎥 INICIAR CÂMERA", bg="#3498db")
        self.recognize_btn_access.config(state=tk.DISABLED, bg="#95a5a6")
        self.capture_btn_register.config(state=tk.DISABLED, bg="#95a5a6")
        self.verify_btn.config(state=tk.DISABLED, bg="#95a5a6")
        
        self.camera_canvas_access.delete("all")
        self.camera_canvas_register.delete("all")
        self.camera_canvas_verify.delete("all")
    
    def update_camera(self):
        if self.camera_active and self.cap:
            try:
                ret, frame = self.cap.read()
                if ret:
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    img = Image.fromarray(frame_rgb)
                    
                    canvas_width = 640
                    canvas_height = 480
                    
                    img_ratio = img.width / img.height
                    canvas_ratio = canvas_width / canvas_height
                    
                    if img_ratio > canvas_ratio:
                        new_width = canvas_width
                        new_height = int(canvas_width / img_ratio)
                    else:
                        new_height = canvas_height
                        new_width = int(canvas_height * img_ratio)
                    
                    img_resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                    img_tk = ImageTk.PhotoImage(image=img_resized)
                    
                    x_offset = (canvas_width - new_width) // 2
                    y_offset = (canvas_height - new_height) // 2
                    
                    self.camera_canvas_access.delete("all")
                    self.camera_canvas_register.delete("all")
                    self.camera_canvas_verify.delete("all")
                    
                    self.camera_canvas_access.create_image(x_offset, y_offset, anchor=tk.NW, image=img_tk)
                    self.camera_canvas_register.create_image(x_offset, y_offset, anchor=tk.NW, image=img_tk)
                    self.camera_canvas_verify.create_image(x_offset, y_offset, anchor=tk.NW, image=img_tk)
                    
                    self.camera_canvas_access.image = img_tk
                    self.camera_canvas_register.image = img_tk
                    self.camera_canvas_verify.image = img_tk
                    
            except Exception as e:
                print(f"Erro câmera: {e}")
                self.stop_camera()
            
            if self.camera_active:
                self.root.after(30, self.update_camera)
    
    def capture_photo(self):
        if self.cap and self.camera_active:
            ret, frame = self.cap.read()
            if ret:
                vital, msg = self.verificar_vitalidade(frame)
                if not vital:
                    messagebox.showerror("Problema de Segurança", f"Não foi possível verificar vitalidade: {msg}")
                    return None
                
                if not os.path.exists("temp"):
                    os.makedirs("temp")
                
                save_path = "temp/captura_temp.jpg"
                cv2.imwrite(save_path, frame)
                messagebox.showinfo("Sucesso", "Foto capturada com sucesso!")
                return save_path
        
        messagebox.showerror("Erro", "Não foi possível capturar foto")
        return None
    
    def register_person(self):
        nome = self.name_entry_register.get().strip()
        if not nome:
            messagebox.showwarning("Aviso", "Digite um nome para cadastrar")
            return
        
        if not self.camera_active:
            messagebox.showwarning("Aviso", "Câmera não está ativa!")
            return
        
        def register_thread():
            self.result_text_register.insert(tk.END, f"👤 Cadastrando: {nome}\n")
            self.result_text_register.see(tk.END)
            
            photo_path = self.capture_photo()
            if not photo_path:
                return
            
            email = self.email_entry_register.get()
            
            nivel_selecionado = self.level_combo_register.get()
            nivel_seguranca = int(nivel_selecionado.split(' - ')[0])
            
            self.result_text_register.insert(tk.END, f"🎯 Nível selecionado: {nivel_selecionado}\n")
            self.result_text_register.see(tk.END)
            
            self.result_text_register.insert(tk.END, "🔄 Enviando para servidor...\n")
            self.result_text_register.see(tk.END)
            
            result = self.api_client.register_face(photo_path, nome, email, nivel_seguranca)
            self.root.after(0, lambda: self.show_register_result(result))
        
        threading.Thread(target=register_thread, daemon=True).start()
    
    def show_register_result(self, result):
        self.result_text_register.insert(tk.END, f"\n{'='*50}\n")
        self.result_text_register.insert(tk.END, f"📋 CADASTRO\n")
        self.result_text_register.insert(tk.END, f"{'='*50}\n")
        
        if 'error' in result:
            self.result_text_register.insert(tk.END, f"❌ ERRO: {result['error']}\n")
        elif result.get('success'):
            nivel_desc = {
                0: "Administrador do Sistema",
                1: "Acesso Técnico",
                2: "Acesso Executivo",
                3: "Acesso Ministerial"
            }.get(result.get('nivel_seguranca', 1), "Desconhecido")
            
            self.result_text_register.insert(tk.END, f"✅ SUCESSO: {result['message']}\n")
            self.result_text_register.insert(tk.END, f"🆔 ID: {result['pessoa_id']}\n")
            self.result_text_register.insert(tk.END, f"⭐ Nível: {nivel_desc}\n")
            self.result_text_register.insert(tk.END, f"📊 Qualidade: {result['qualidade_face']}\n")
            
            self.name_entry_register.delete(0, tk.END)
            self.email_entry_register.delete(0, tk.END)
            self.level_combo_register.set('1 - Acesso Técnico')
        
        self.result_text_register.insert(tk.END, f"{'='*50}\n\n")
        self.result_text_register.see(tk.END)
    
    def recognize_face(self):
        if not self.camera_active:
            messagebox.showwarning("Aviso", "Câmera não está ativa!")
            return
        
        def recognize_thread():
            self.result_text_access.insert(tk.END, "🔍 Reconhecendo...\n")
            self.result_text_access.see(tk.END)
            
            photo_path = self.capture_photo()
            if not photo_path:
                return
            
            self.result_text_access.insert(tk.END, "🔄 Processando...\n")
            self.result_text_access.see(tk.END)
            
            result = self.api_client.recognize_face(photo_path)
            self.root.after(0, lambda: self.show_recognize_result(result))
        
        threading.Thread(target=recognize_thread, daemon=True).start()
    
    def show_recognize_result(self, result):
        self.result_text_access.insert(tk.END, f"\n{'='*50}\n")
        self.result_text_access.insert(tk.END, f"📋 RECONHECIMENTO\n")
        self.result_text_access.insert(tk.END, f"{'='*50}\n")
        
        if result.get('recognized'):
            nivel_desc = {
                0: "Administrador do Sistema",
                1: "Acesso Técnico",
                2: "Acesso Executivo",
                3: "Acesso Ministerial"
            }.get(result['person']['nivel_seguranca'], "Desconhecido")
            
            self.result_text_access.insert(tk.END, f"✅ ACESSO PERMITIDO\n")
            self.result_text_access.insert(tk.END, f"👤 Usuário: {result['person']['nome']}\n")
            self.result_text_access.insert(tk.END, f"🎯 Nível: {nivel_desc}\n")
            self.result_text_access.insert(tk.END, f"📊 Confiança: {result.get('confidence', 0):.1%}\n")
            
            self.usuario_atual = result['person']['nome']
            self.nivel_usuario_atual = result['person']['nivel_seguranca']
            self.pessoa_id_atual = result['person']['id']
            
            if self.nivel_usuario_atual == 0:
                self.result_text_access.insert(tk.END, f"⚠️  Administrador: Acesso ao cofre não permitido\n")
                messagebox.showinfo("Acesso Admin", 
                                  "Administradores não têm acesso ao conteúdo do cofre por segurança.\n\n"
                                  "Use as configurações do sistema para gerenciar usuários.")
            else:
                self.root.after(2000, self.acessar_cofre)
                
        else:
            self.result_text_access.insert(tk.END, f"❌ ACESSO NEGADO\n")
            if result.get('message'):
                self.result_text_access.insert(tk.END, f"📝 Motivo: {result['message']}\n")
        
        self.result_text_access.insert(tk.END, f"{'='*50}\n\n")
        self.result_text_access.see(tk.END)
    
    def acessar_cofre(self):
        self.show_frame("cofre")
    
    def atualizar_info_usuario(self):
        if hasattr(self, 'user_label') and hasattr(self, 'level_label'):
            self.user_label.config(text=f"👤: {self.usuario_atual}")
            
            nivel_desc = {
                0: "👑 Administrador",
                1: "🥉 Técnico",
                2: "🥈 Executivo", 
                3: "🥇 Ministerial"
            }.get(self.nivel_usuario_atual, "Desconhecido")
            
            self.level_label.config(text=f"🎯 Nível: {self.nivel_usuario_atual} ({nivel_desc})")
    
    def carregar_arquivos_cofre(self):
        if not self.usuario_atual or not self.nivel_usuario_atual:
            messagebox.showwarning("Aviso", "Nenhum usuário identificado")
            return
        
        if self.nivel_usuario_atual == 0:
            messagebox.showinfo("Acesso Admin", 
                              "Administradores não têm acesso ao conteúdo do cofre por segurança.")
            return
        
        def carregar_thread():
            try:
                response = requests.get(
                    f"{self.api_client.base_url}/cofre/arquivos",
                    params={"nivel_usuario": self.nivel_usuario_atual},
                    timeout=10
                )
                
                result = response.json()
                
                if result['status'] == 'success':
                    self.root.after(0, lambda: self.mostrar_arquivos_cofre(result['arquivos']))
                else:
                    self.root.after(0, lambda: messagebox.showerror("Erro", result['message']))
                    
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Erro", f"Erro ao carregar arquivos: {e}"))
        
        threading.Thread(target=carregar_thread, daemon=True).start()
    
    def mostrar_arquivos_cofre(self, arquivos):
        for item in self.tree_arquivos.get_children():
            self.tree_arquivos.delete(item)
        
        for arquivo in arquivos:
            tamanho = self.formatar_tamanho(arquivo.get('tamanho_bytes', 0))
            
            data = arquivo.get('data_upload', '')
            if data:
                data = data.split('T')[0]
            
            self.tree_arquivos.insert('', tk.END, values=(
                arquivo['nome_arquivo'],
                arquivo.get('setor_nome', 'N/A'),
                arquivo['nivel_requerido'],
                arquivo.get('tipo_arquivo', 'N/A'),
                tamanho,
                data
            ), tags=(f"nivel{arquivo['nivel_requerido']}",))
        
        self.tree_arquivos.tag_configure('nivel1', background='#e8f5e8')
        self.tree_arquivos.tag_configure('nivel2', background='#fff3cd')
        self.tree_arquivos.tag_configure('nivel3', background='#f8d7da')
        
        self.atualizar_info_usuario()
    
    def formatar_tamanho(self, bytes_size):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if bytes_size < 1024.0:
                return f"{bytes_size:.1f} {unit}"
            bytes_size /= 1024.0
        return f"{bytes_size:.1f} TB"
    
    def upload_arquivo(self):
        if not self.usuario_atual or not self.nivel_usuario_atual:
            messagebox.showwarning("Aviso", "Nenhum usuário identificado")
            return
        
        filepath = filedialog.askopenfilename(
            title="Selecionar arquivo para o cofre",
            filetypes=[
                ("Todos os arquivos", "*.*"),
                ("Documentos PDF", "*.pdf"),
                ("Documentos Word", "*.docx"),
                ("Planilhas", "*.xlsx"),
                ("Imagens", "*.jpg *.png *.jpeg"),
                ("Arquivos de dados", "*.dat *.csv *.txt")
            ]
        )
        
        if not filepath:
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Informações do Arquivo")
        dialog.geometry("400x300")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Nome do arquivo:").pack(pady=5)
        nome_entry = ttk.Entry(dialog, width=50)
        nome_entry.insert(0, os.path.basename(filepath))
        nome_entry.pack(pady=5)
        
        ttk.Label(dialog, text="Descrição:").pack(pady=5)
        desc_entry = ttk.Text(dialog, width=50, height=4)
        desc_entry.pack(pady=5)
        
        ttk.Label(dialog, text="Setor:").pack(pady=5)
        setor_combo = ttk.Combobox(dialog, state='readonly')
        setor_combo.pack(pady=5)
        
        ttk.Label(dialog, text="Nível de segurança requerido:").pack(pady=5)
        nivel_combo = ttk.Combobox(dialog, 
                                  values=['1 - Acesso Técnico', '2 - Acesso Executivo', '3 - Acesso Ministerial'],
                                  state='readonly')
        nivel_combo.set('1 - Acesso Técnico')
        nivel_combo.pack(pady=5)
        
        def carregar_setores():
            try:
                response = requests.get(f"{self.api_client.base_url}/cofre/setores", timeout=5)
                if response.status_code == 200:
                    result = response.json()
                    setores = [f"{s['id']} - {s['nome']}" for s in result['setores']]
                    setor_combo['values'] = setores
                    if setores:
                        setor_combo.set(setores[0])
            except Exception as e:
                messagebox.showerror("Erro", f"Erro ao carregar setores: {e}")
        
        carregar_setores()
        
        def confirmar_upload():
            nome_arquivo = nome_entry.get().strip()
            descricao = desc_entry.get("1.0", tk.END).strip()
            setor_selecionado = setor_combo.get()
            nivel_requerido = int(nivel_combo.get().split(' - ')[0])
            
            if not nome_arquivo:
                messagebox.showwarning("Aviso", "Nome do arquivo é obrigatório")
                return
            
            if not setor_selecionado:
                messagebox.showwarning("Aviso", "Selecione um setor")
                return
            
            setor_id = int(setor_selecionado.split(' - ')[0])
            
            def upload_thread():
                try:
                    with open(filepath, 'rb') as file:
                        files = {'file': file}
                        data = {
                            'nome_arquivo': nome_arquivo,
                            'descricao': descricao,
                            'setor_id': setor_id,
                            'nivel_requerido': nivel_requerido,
                            'pessoa_id': self.pessoa_id_atual
                        }
                        
                        response = requests.post(
                            f"{self.api_client.base_url}/cofre/upload",
                            files=files,
                            data=data,
                            timeout=30
                        )
                    
                    result = response.json()
                    
                    if result['status'] == 'success':
                        self.root.after(0, lambda: messagebox.showinfo("Sucesso", result['message']))
                        self.root.after(0, self.carregar_arquivos_cofre)
                        self.root.after(0, dialog.destroy)
                    else:
                        self.root.after(0, lambda: messagebox.showerror("Erro", result['message']))
                        
                except Exception as e:
                    self.root.after(0, lambda: messagebox.showerror("Erro", f"Erro no upload: {e}"))
            
            threading.Thread(target=upload_thread, daemon=True).start()
        
        ttk.Button(dialog, text="📤 UPLOAD", command=confirmar_upload).pack(pady=10)
        ttk.Button(dialog, text="Cancelar", command=dialog.destroy).pack(pady=5)
    
    def gerenciar_usuarios(self):
        def gerenciar_thread():
            self.result_text_config.delete(1.0, tk.END)
            self.result_text_config.insert(tk.END, "🔄 Carregando lista de usuários...\n")
            
            try:
                response = requests.get(f"{self.api_client.base_url}/configuracoes/listar-usuarios")
                result = response.json()
                
                if result['status'] == 'success':
                    usuarios = result['usuarios']
                    self.root.after(0, lambda: self.mostrar_usuarios(usuarios))
                else:
                    self.root.after(0, lambda: self.result_text_config.insert(tk.END, f"❌ Erro: {result['message']}\n"))
                    
            except Exception as e:
                self.root.after(0, lambda: self.result_text_config.insert(tk.END, f"❌ Erro ao carregar usuários: {e}\n"))
        
        threading.Thread(target=gerenciar_thread, daemon=True).start()
    
    def mostrar_usuarios(self, usuarios):
        self.result_text_config.delete(1.0, tk.END)
        self.result_text_config.insert(tk.END, f"👥 LISTA DE USUÁRIOS ({len(usuarios)} encontrados)\n")
        self.result_text_config.insert(tk.END, "="*80 + "\n")
        
        for usuario in usuarios:
            nivel_desc = {
                0: "Administração do Sistema",
                1: "Acesso Técnico",
                2: "Acesso Executivo", 
                3: "Acesso Ministerial"
            }.get(usuario['nivel_seguranca'], "Desconhecido")
            
            self.result_text_config.insert(tk.END, f"🆔 ID: {usuario['id']}\n")
            self.result_text_config.insert(tk.END, f"👤 Nome: {usuario['nome']}\n")
            self.result_text_config.insert(tk.END, f"📧 Email: {usuario.get('email', 'Não informado')}\n")
            self.result_text_config.insert(tk.END, f"🎯 Nível: {usuario['nivel_seguranca']} - {nivel_desc}\n")
            self.result_text_config.insert(tk.END, f"📅 Cadastro: {usuario.get('created_at', 'N/A')}\n")
            self.result_text_config.insert(tk.END, f"[EXCLUIR] - Digite: excluir {usuario['id']}\n")
            self.result_text_config.insert(tk.END, "-" * 80 + "\n")
        
        self.result_text_config.insert(tk.END, "\n💡 Para excluir um usuário, digite: excluir [ID]\n")
        self.result_text_config.insert(tk.END, "Exemplo: excluir 5\n\n")
        
        command_frame = ttk.Frame(self.config_frame)
        command_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(command_frame, text="Comando:").pack(side=tk.LEFT)
        command_entry = ttk.Entry(command_frame, width=20)
        command_entry.pack(side=tk.LEFT, padx=5)
        
        def executar_comando():
            comando = command_entry.get().strip()
            if comando.startswith('excluir '):
                try:
                    usuario_id = int(comando.split()[1])
                    self.excluir_usuario(usuario_id)
                except (ValueError, IndexError):
                    messagebox.showerror("Erro", "Formato inválido. Use: excluir [ID]")
            else:
                messagebox.showwarning("Aviso", "Comando não reconhecido")
        
        ttk.Button(command_frame, text="Executar", command=executar_comando).pack(side=tk.LEFT, padx=5)
    
    def excluir_usuario(self, usuario_id):
        def excluir_thread():
            try:
                response = requests.post(
                    f"{self.api_client.base_url}/configuracoes/excluir-usuario",
                    json={"pessoa_id": usuario_id}
                )
                result = response.json()
                
                if result['status'] == 'success':
                    self.root.after(0, lambda: messagebox.showinfo("Sucesso", result['message']))
                    self.root.after(0, self.gerenciar_usuarios)
                else:
                    self.root.after(0, lambda: messagebox.showerror("Erro", result['message']))
                    
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Erro", f"Erro ao excluir usuário: {e}"))
        
        if messagebox.askyesno("Confirmar", f"Tem certeza que deseja excluir o usuário ID {usuario_id}?"):
            threading.Thread(target=excluir_thread, daemon=True).start()
    
    def visualizar_auditoria(self):
        def auditoria_thread():
            self.result_text_config.delete(1.0, tk.END)
            self.result_text_config.insert(tk.END, "🔄 Carregando registros de acesso...\n")
            
            try:
                response = requests.get(f"{self.api_client.base_url}/configuracoes/registros-acesso?limite=50")
                result = response.json()
                
                if result['status'] == 'success':
                    registros = result['registros']
                    self.root.after(0, lambda: self.mostrar_auditoria(registros))
                else:
                    self.root.after(0, lambda: self.result_text_config.insert(tk.END, f"❌ Erro: {result['message']}\n"))
                    
            except Exception as e:
                self.root.after(0, lambda: self.result_text_config.insert(tk.END, f"❌ Erro ao carregar auditoria: {e}\n"))
        
        threading.Thread(target=auditoria_thread, daemon=True).start()
    
    def mostrar_auditoria(self, registros):
        self.result_text_config.delete(1.0, tk.END)
        self.result_text_config.insert(tk.END, f"📊 AUDITORIA DE ACESSO ({len(registros)} registros)\n")
        self.result_text_config.insert(tk.END, "="*100 + "\n")
        
        for registro in registros:
            icones = {
                'entrada': '✅',
                'saida': '🚪', 
                'cadastro': '👤',
                'tentativa_falha': '❌'
            }
            icone = icones.get(registro['tipo_acesso'], '📝')
            
            self.result_text_config.insert(tk.END, f"{icone} {registro['tipo_acesso'].upper()}\n")
            self.result_text_config.insert(tk.END, f"   👤 Usuário: {registro.get('pessoa_nome', 'Não identificado')}\n")
            self.result_text_config.insert(tk.END, f"   🕐 Data/Hora: {registro['data_hora']}\n")
            self.result_text_config.insert(tk.END, f"   📋 Detalhes: {registro['detalhes']}\n")
            if registro.get('ip_address'):
                self.result_text_config.insert(tk.END, f"   🌐 IP: {registro['ip_address']}\n")
            self.result_text_config.insert(tk.END, "-" * 100 + "\n")

if __name__ == "__main__":
    root = tk.Tk()
    app = FacialDesktopApp(root)
    root.mainloop()