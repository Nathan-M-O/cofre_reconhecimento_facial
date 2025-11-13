from app.main import create_app

app = create_app()

if __name__ == '__main__':
    print("=" * 50)
    print("SISTEMA COFRE SEGURANÇA FACIAL")
    print("Iniciando servidor...")
    print("http://localhost:5000")
    print("Checagem de status: http://localhost:5000/health")
    print("=" * 50)
    
    app.run(host='0.0.0.0', port=5000, debug=True)