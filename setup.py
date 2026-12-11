"""
Setup script for AI Professor platform.
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="ai-professor",
    version="1.0.0",
    author="AI Professor Team",
    author_email="team@ai-professor.com",
    description="Scalable AI training platform for medical education",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/ai-professor/ai-professor-python",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Education",
        "Topic :: Education",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    python_requires=">=3.8",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.4.3",
            "pytest-asyncio>=0.21.1",
            "black>=23.11.0",
            "flake8>=6.1.0",
            "mypy>=1.7.1",
        ],
        "api": [
            "fastapi>=0.104.1",
            "uvicorn[standard]>=0.24.0",
            "python-multipart>=0.0.6",
        ],
        "full": [
            "torch>=2.2.0",
            "torchvision>=0.17.0",
            "transformers>=4.36.0",
            "openai-whisper>=20231117",
            "ffmpeg-python>=0.2.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "ai-professor=ai_professor.api.main:main",
        ],
    },
    include_package_data=True,
    package_data={
        "ai_professor": [
            "prompts/*.txt",
        ],
    },
) 