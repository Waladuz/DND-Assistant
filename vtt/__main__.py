def main():
    from gevent import monkey

    monkey.patch_all()

    import os

    from . import create_app

    application = create_app()
    application.extensions["socketio"].run(
        application, host="127.0.0.1", port=int(os.environ.get("VTT_PORT", 8080)), log_output=False,
    )

if __name__ == "__main__":
    main()
