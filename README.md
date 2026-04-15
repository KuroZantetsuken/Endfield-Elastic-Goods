# Endfield Elastic Goods Scanner

This is an automation tool for *Arknights: Endfield*. It scans the "Elastic Goods" prices in the game and calculates profit margins using computer vision to read the screen and simulates input to navigate the menus.

## Features

- **GUI**: Designed to match the game's interface (Light and Dark modes included).
- **Overlay**: Shows real-time status on top of the game window.
- **Lightweight OCR**: Recognizes the specific fonts used in the game.
- **Scanning**: Automatically moves through the list of items, grabs the details, and does the math.

## Installation

1. **Clone the repo**:
   ```bash
   git clone https://github.com/KuroZantestuken/Endfield-Elastic-Goods.git
   cd Endfield-Elastic-Goods
   ```

2. **Set up the environment**:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. **Install the libraries**:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### Running it

You need to run this as Administrator to allow input automation. This is because the game itself is required to be run as admin, and only other admin level programs can interact with it.

```bash
sudo python main.py
```

### Building it

If you want a standalone `.exe`, use PyInstaller:

```bash
pyinstaller ElasticGoodsOCR.spec
```

## License

This is for educational and personal use. Be careful and respect the game's terms of service.

## AI Disclosure
This project was created with the help of LLM tools. I try to understand and review every change made by code generators, but I am an amateur and do this for fun and to create helpful tools for myself.
