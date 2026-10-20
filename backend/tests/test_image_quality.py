from io import BytesIO
from PIL import Image
import pytest
from app.services.image_quality import inspect_image
def test_reject_type():
    with pytest.raises(ValueError): inspect_image(b'abc','text/plain')
def test_small_image_rejected():
    b=BytesIO();Image.new('RGB',(100,100),'gray').save(b,'PNG');assert inspect_image(b.getvalue(),'image/png').status=='rejected'

