from PIL import Image
import pytesseract

def extract_cnic_from_image(image_path: str) -> dict:
    try:
        text = pytesseract.image_to_string(Image.open(image_path))

        import re
        match = re.search(r"\b(\d{5}-\d{7}-\d)\b", text)
        cnic = match.group(1) if match else None
        return {"cinc": cnic, "raw_text": text}
    except Exception as e:
        return {"cnic": None, "error": str(e)}
    