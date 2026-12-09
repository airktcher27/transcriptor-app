from transcriptor.cuda import preparar_linux

preparar_linux()  # en Linux, antes de cargar nada: deja visibles las librerías de CUDA

from transcriptor.ventana import main  # noqa: E402

if __name__ == "__main__":
    main()
