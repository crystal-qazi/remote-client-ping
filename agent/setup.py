from cx_Freeze import setup, Executable

setup(
    name="MyAgent",
    version="1.0",
    description="Ping Agent",
    executables=[Executable("agent.py", base=None)]
)
