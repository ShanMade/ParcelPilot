"""Streamlit Community Cloud entry point.

Streamlit's deployment form defaults to a main file named
``streamlit_app.py``, while ParcelPilot's app lives in ``app.py``
(so it also runs locally with ``streamlit run app.py``). This shim
simply delegates to ``app.main()`` so both entry points work.
"""

from app import main

if __name__ == "__main__":
    main()
