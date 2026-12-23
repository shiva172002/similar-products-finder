# AI-Powered E-Commerce Intelligence Platform

**Similarity AI** helps you start with one product, find its closest matches and see what drives each score. The sample catalog contains **150 products across 10 categories and 67 brands**. A single FastAPI server delivers the storefront and computes the recommendations on your computer.

| Module | What you can demonstrate |
|---|---|
| Similar Products Finder | Search, compare and explain content-based matches |
| Customer Segmentation | Explore RFM scores and six K-Means groups |
| Churn Prediction | Inspect 60-day churn scores and evaluation |
| Sales Demand Forecasting | Forecast 7, 14 or 30 days of demand with an LSTM |
| Review Intelligence | Classify sentiment and predict stars with a shared text encoder |

[Installation](docs/INSTALLATION_GUIDE.md) · [Architecture](docs/SYSTEM_ARCHITECTURE.md) · [API](docs/API_DOCUMENTATION.md) · [Model validation](docs/ML_MODEL_VALIDATION_REPORT.md) · [Deployment](docs/DEPLOYMENT_GUIDE.md) · [Interview prep](docs/INTERVIEW_PREPARATION.md) · [Technical report](docs/FINAL_PROJECT_REPORT.md)

[Run on Windows](#run-on-windows) · [Try the demos](#three-live-demos) · [Understand the math](#how-the-model-works) · [Explore the API](#api-reference) · [Run tests](#testing)

## Storefront and admin access

[Shoppers](http://127.0.0.1:8000/) can search, compare and find similar products without signing in.

Choose [Admin login](http://127.0.0.1:8000/admin) and enter ID `admin` and password `admin` for the local demo. Customer Segmentation opens first. Use the navigation for Churn Prediction, Sales Forecasting, Review Intelligence or **Sign out**. On small screens open the menu first.

Admin access covers analytics pages, APIs, exports, extended health checks and API documentation. Sessions expire after one hour or a server restart. Use one local server process. Keep this demo on loopback with synthetic data. Set `FINDER_ADMIN_PASSWORD` before starting the server to override the public demo password.

For the analytics examples, create a session in the same PowerShell terminal after starting the server.

```powershell
$password = if ($env:FINDER_ADMIN_PASSWORD) { $env:FINDER_ADMIN_PASSWORD } else { 'admin' }
$body = @{ username = 'admin'; password = $password } | ConvertTo-Json
Invoke-RestMethod 'http://127.0.0.1:8000/admin/login' -Method Post -Body $body -ContentType 'application/json' -SessionVariable adminSession
```

The same server now includes **[Customer Segmentation](#customer-segmentation)**. Explore synthetic purchase histories, explain a customer's RFM scores and see why K-Means grouped them with other buyers.

[Open the local dashboard](http://127.0.0.1:8000/customer-segmentation) · [Three customer demos](#three-customer-demos) · [Customer API](#customer-analytics-api) · [RFM and K-Means math](docs/RFM_ANALYSIS.md) · [Segment definitions](docs/SEGMENT_DEFINITIONS.md)

**Current scope:** this repository implements product similarity and customer segmentation only. It does not currently generate churn labels, expose a churn-prediction endpoint, or train/load a TensorFlow/Keras churn model. The segmentation module is unsupervised RFM clustering; its segments are not churn predictions.

![Similarity AI product search and live recommendation preview](docs/storefront.png)

## Review Intelligence · sentiment and star prediction

[Open Review Intelligence](http://127.0.0.1:8000/review-analysis) · [Six demos](http://127.0.0.1:8000/review-analysis#demo) · [Summary](http://127.0.0.1:8000/reviews/summary) · [Model metrics](http://127.0.0.1:8000/reviews/model-metrics) · [Swagger](http://127.0.0.1:8000/docs)

Use the admin login above. This fifth module shares the FastAPI process with recommendations, segmentation, churn and demand forecasting. Shoppers see aggregated feedback and better-rated alternatives in product details. Raw reviews, exports and customer analytics require an admin session.

The supplied model is ready for inference. The 6,000 synthetic English reviews are linked to completed purchases. Shared generator vocabulary makes the perfect synthetic test scores optimistic. Try the mixed and sarcastic reviews to see the limitations.

Read [the walkthrough and API](docs/REVIEW_SENTIMENT_ANALYSIS.md), [preprocessing](docs/NLP_PREPROCESSING.md), [architecture](docs/REVIEW_MODEL_ARCHITECTURE.md) and [evaluation](docs/REVIEW_MODEL_EVALUATION.md).

### Windows and VS Code

Use PowerShell in the repository root. The existing environment needs no additional packages. Only for a fresh environment, install the listed dependencies with `python -m pip install -r requirements.txt`.

```powershell
.\.venv\Scripts\Activate.ps1
python -c "import tensorflow as tf; print(tf.__version__)"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [the storefront](http://127.0.0.1:8000/), [the review dashboard](http://127.0.0.1:8000/review-analysis) or [Swagger](http://127.0.0.1:8000/docs) in your browser. Use [health](http://127.0.0.1:8000/health?include_reviews=true) after login to check the review artifacts.

### Reproduce the review model

Generation and training replace only the review sample and its artifacts. Run them with the server stopped if you want to rebuild that bundle. The optional BiLSTM benchmark adds a comparison to the report. Evaluation and tests also work with the supplied model.

```powershell
.\.venv\Scripts\Activate.ps1
python -m tools.generate_reviews
python -m backend.training.train_review_model
python -m backend.training.compare_review_lstm
python -m backend.training.evaluate_review_model
python -m pytest -q
```

After restarting the server, run the browser checks with the installed Selenium, Chrome and compatible local driver.

```powershell
$env:SE_OFFLINE = 'true'
$env:SE_AVOID_STATS = 'true'
python tools/review_browser_tests.py
```

## Project 3 · Sales demand forecasting

[Sales dashboard](http://127.0.0.1:8000/sales-forecasting) · [Backtest](http://127.0.0.1:8000/sales-forecasting#backtest) · [Setup, data, model and evaluation](docs/SALES_FORECASTING.md)

The shared LSTM estimates daily quantities for **7, 14 or 30 days** across 150 products and ten categories. The [sample data](backend/data/sales_history.csv) is synthetic and independent of the customer orders. The supplied [trained model](backend/models/sales_forecast_model.keras) uses lagged sales, moving averages and cyclical weekday and month features. Product-level daily RMSE on five 30-day hold-out blocks was **5.68 units** compared with **6.36** for a seven-day average. See the [full report](backend/models/sales_forecast_metrics.json).

From the repository root, use the existing environment and start the shared server.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app
```

Open the dashboard and try the Apple iPhone 15, Sony WH-1000XM5 or Nike Air Max 270 cards. Compare recent sales with the dashed forecast, then switch to Backtest for held-out outcomes. The stock calculator uses hypothetical inputs.

```powershell
Invoke-RestMethod -WebSession $adminSession 'http://127.0.0.1:8000/forecast' -Method Post -ContentType 'application/json' -Body '{"product_id":1,"horizon_days":7}'
Invoke-RestMethod -WebSession $adminSession 'http://127.0.0.1:8000/forecast' -Method Post -ContentType 'application/json' -Body '{"category":"Shoes","horizon_days":30}'
.\.venv\Scripts\python.exe -m backend.training.evaluate_forecast_model
```

For controlled retraining use `python -m backend.training.train_forecast_model` in the activated environment and restart the app. This replaces only forecasting artifacts. The existing [health endpoint](http://127.0.0.1:8000/health) supports [optional forecasting diagnostics](http://127.0.0.1:8000/health?include_forecast=true).

## Customer churn prediction

[Open Churn Prediction](http://127.0.0.1:8000/churn-prediction) · [Try Demo](http://127.0.0.1:8000/churn-prediction#demo) · [Performance](http://127.0.0.1:8000/churn-prediction#model) · [Interactive network](http://127.0.0.1:8000/churn-prediction#learn)

Start with product similarity, use RFM and K-Means to describe buyers, then learn from past outcomes to estimate future inactivity. The three modules share one server and the original CSVs. [Pipeline and nine diagrams](docs/CHURN_PREDICTION.md) · [Inputs and worked JSON](docs/CHURN_FEATURES.md) · [Results and limitations](docs/MODEL_EVALUATION.md) · [Retention rules](docs/RETENTION_STRATEGIES.md)

**Demonstration only.** For customers who bought in the previous 60 days, the network estimates no qualifying purchase in the next 60 days. On the newest period its ROC-AUC was 0.543 versus 0.606 for recency logistic regression. The selected cutoff generated 2,394 false positives. The dashboard separates risk bands, historical outcomes and marketing suggestions.

### Windows and VS Code

Use the existing 64-bit environment. Python 3.14.3, TensorFlow 2.22.0 and Keras 3.16.0 were tested locally. For a fresh checkout create it with `py -3.14 -m venv .venv` first. In VS Code select `.venv\Scripts\python.exe`. The standard `.\run.bat` launches the app using the included weights. For manual startup run the following in PowerShell from the repository root.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python -c "import tensorflow as tf; print(tf.__version__, tf.keras.__version__)"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

If script activation is disabled use `.venv\Scripts\python.exe` in place of `python`. In a second terminal use the same environment. The first churn request loads TensorFlow and can take several seconds.

```powershell
.\.venv\Scripts\Activate.ps1
Start-Process 'http://127.0.0.1:8000/'
Start-Process 'http://127.0.0.1:8000/churn-prediction'
Start-Process 'http://127.0.0.1:8000/docs'
Invoke-RestMethod -WebSession $adminSession 'http://127.0.0.1:8000/health?include_segmentation=true&include_churn=true'
Invoke-RestMethod -WebSession $adminSession 'http://127.0.0.1:8000/churn/summary'
Invoke-RestMethod -WebSession $adminSession 'http://127.0.0.1:8000/churn/model-metrics'
Invoke-RestMethod -WebSession $adminSession 'http://127.0.0.1:8000/churn/predict' -Method Post -ContentType 'application/json' -Body '{"customer_id":"CUST0525"}'
python -m pytest -q
python -m pip install selenium
python tools/browser_tests.py
python tools/segmentation_browser_tests.py
python tools/churn_browser_tests.py
```

Chrome and Selenium are only needed for browser tests. They exercise the running server, including analytics refresh and temporary CSV exports. To explore scores open CUST0525, CUST0151 or CUST0015 in Customer Risk. In Predict Churn choose Load Example, Compare Scenarios, adjust monthly spending and compare again. Ask the analytics assistant “Why is CUST0525 likely to churn?” The shopping assistant stays separate.

### Controlled retraining

Stop the server and back up `backend/models` before replacing the bundle. Input preparation uses existing data in memory. The first command validates snapshot creation without writing CSVs. The last command reloads the saved network and recomputes test metrics without fitting.

```powershell
python -m backend.services.churn_features
python -m backend.training.train_churn_model
python -m backend.training.evaluate_churn_model
.\run.bat
```

Set `HORIZON` to 60 or 90 in `backend/churn_config.py` before training. `THRESHOLD = None` selects validation F1, or supply a fixed decimal cutoff before training. `BANDS` sets display thresholds separately. Keep each generated bundle together. Restart after replacing artifacts. For HTTP 503 check the extended health endpoint, verify dependencies, restore matching files or retrain. Only use trusted local bundles. Use synthetic records and keep the demo on loopback.

### Churn API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/churn/summary` · `/churn/analytics` | Eligibility, exposure, demos, chart data |
| GET | `/churn/customers` | Search, segment, status, risk, declining, min/max spending, recency and probability, descending sort and pagination |
| GET | `/churn/customer/{customer_id}` · `/churn/retention/{customer_id}` | Full profile and sensitivity or suggested actions |
| POST | `/churn/predict` | Exactly one of customer_id or the ten numerical features |
| POST | `/churn/predict-batch` | JSON object with customer_ids array of 1–200 IDs. Uses cached vectorised scores |
| GET | `/churn/model-metrics` · `/churn/feature-importance` | Saved evaluation, history and permutation analysis |
| POST | `/churn/refresh` | Rescore snapshot with `X-Requested-With: XMLHttpRequest` |
| GET | `/health?include_churn=true` | Opt-in diagnostic fields preserve the original health response |

Example filter — `/churn/customers?min_probability=0.3&sort=monetary&page_size=12`. API probabilities use fractions. The UI displays percentages. Invalid inputs return 422 and unknown IDs return 404.

### Integration map

```text
backend/
  main.py, routes/health.py             shared registration and optional diagnostics
  churn_config.py, churn_schemas.py     configuration and validation
  routes/churn.py                       HTTP interface
  services/
    churn_features.py                   historical windows, labels, temporal splits
    churn_preprocessing.py              train-only NumPy transformations
    churn_model.py                      Keras construction and bundle loading
    churn_prediction.py                 scoring, explanations, analytics, demo selection
    retention_recommendations.py        marketing rules
  training/                             train_churn_model.py, evaluate_churn_model.py
  models/                               churn_model.keras, churn_scaler.npz, JSON reports, MODEL.md
  tests/                                test_churn_features.py, test_churn_api.py
frontend/
  churn-prediction.html, css/churn-prediction.css
  js/churn-{api,charts,chat,learning,motion,prediction,simulator,views}.js
  assets/motion-icons/segmentation.js   shared Canvas icons
tools/churn_browser_tests.py            live Chrome checks
docs/                                   four linked technical guides
```

Existing integration points include `frontend/index.html`, `customer-segmentation.html`, `css/panels.css`, `js/app.js` and `js/segmentation-{views,charts,chat}.js`. The original similarity, RFM and K-Means implementations remain unchanged. `.gitattributes` preserves artifact byte checksums across Windows checkouts.

## The problem and the goal

A search for “phone” gives you a list. Once you pick a model, a more useful question is “Which other products have similar features at a comparable price?” An exact filter can miss a close alternative from another brand.

This project has three objectives.

- Rank alternatives from their category, brand, price and written attributes, even for a first-time visitor.
- Explain the ranking with shared attributes and a numerical breakdown that adds up to the score.
- Make the entire path from CSV to browser easy to inspect, test and change while learning Python.

All prices, ratings, availability and specifications are **sample data**. The AI-generated product images are illustrative. Product ranking uses no customer history. All three modules run without paid services, API keys or a cloud database.

## Run on Windows

Install 64-bit Python 3.11 or newer and VS Code with its Python extension. Development used Python 3.14.3. The first installation needs internet access to download packages. After setup, the catalog, model and storefront assets run locally. FastAPI’s default Swagger UI loads its JavaScript and CSS from a CDN.

### Quick start

Double-click **`run.bat`** in the project folder. Alternatively, open PowerShell and run these commands, changing the path if you placed the project elsewhere.

```powershell
Set-Location "$HOME\Downloads\Similar_Products_Finder"
.\run.bat
```

The launcher creates `.venv` if necessary, checks Python and installed packages, and installs dependencies when needed. [tools/launch.py](tools/launch.py) starts Uvicorn and opens your default browser when `/health` reports a ready engine. A second launch reuses the running app. Keep the server window open. Press **Ctrl+C** there to stop it.

| Page | Local address |
| --- | --- |
| Storefront | [http://127.0.0.1:8000/](http://127.0.0.1:8000/) |
| Customer Segmentation | [http://127.0.0.1:8000/customer-segmentation](http://127.0.0.1:8000/customer-segmentation) |
| Health of both modules | [http://127.0.0.1:8000/health?include_segmentation=true](http://127.0.0.1:8000/health?include_segmentation=true) |
| Interactive Swagger documentation | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) |
| Health check | [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) |

### Manual setup in VS Code

Choose this option when developing with automatic reload. Stop any existing server on port 8000 first. Use **File → Open Folder** in VS Code or run `code .` from the project root. Open **Terminal → New Terminal** and follow the block matching your shell.

**PowerShell**

```powershell
Set-Location "$HOME\Downloads\Similar_Products_Finder"
code .
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

**Command Prompt**

```bat
cd /d "%USERPROFILE%\Downloads\Similar_Products_Finder"
code .
python --version
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

The virtual environment gives the project its own packages. In VS Code, press **Ctrl+Shift+P**, choose **Python: Select Interpreter**, and select `.venv\Scripts\python.exe`. On later runs you can skip environment creation and repeat the install only when requirements change.

If PowerShell blocks activation, run the virtual environment’s interpreter directly. This also works without changing the execution policy.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

With Uvicorn still running, open another PowerShell terminal to launch the browser and check the server.

```powershell
Start-Process "http://127.0.0.1:8000/"
Start-Process "http://127.0.0.1:8000/docs"
Invoke-RestMethod "http://127.0.0.1:8000/health"
```

## Explore the storefront

1. Use **Explore Products** to search as you type. Narrow the results by category, brand and price, then sort by price, rating or name. Switch between grid and list views.
2. Open a product to inspect its specifications, availability, tags and rating. Choose **Top 3, 5, 10, 15 or 20** and select **Find Similar Products**.
3. Read the match percentages, price differences and reasons. Start another search from any recommendation, or compare two items side by side. The contribution bars explain the score in percentage points.
4. **Try Demo** opens three ready-to-run examples. **How It Works** walks through the math. Use the theme toggle to switch between light and dark mode.

The floating **Product finder** uses JavaScript rules to turn short requests into catalog filters and API calls. If several products match, select a product to continue. Try these questions.

| Request | What it does |
| --- | --- |
| Find similar products to iPhone 15 | Offers matching models and retrieves recommendations after you choose |
| Show laptops under ₹60,000 | Filters by category and budget |
| Find Samsung smartphones | Combines brand and category |
| Show similar headphones | Asks you to choose the starting headphones |
| Compare two selected products | Opens the comparison window |
| Show available categories | Fetches the categories as clickable choices |

## Three live demos

Choose a demo to calculate its top five matches. These results came from the bundled CSV and default weights. A positive difference means the alternative costs more. Every row in each table matches the starting product’s category. The last column highlights other shared attributes.

![Results for the smartphone demo showing scores, price differences and reasons](docs/demo.png)

### 1. Apple iPhone 15 · ₹59,900

[Run smartphone demo through the API](http://127.0.0.1:8000/products/1/similar?top_n=5)

| Rank | Match | Similarity | Price | Difference | Shared attributes |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | Apple iPhone 15 Plus | 88.50% | ₹69,900 | +₹10,000 | Apple, A16 Bionic, 5G, iOS, OLED |
| 2 | Apple iPhone 14 | 81.82% | ₹49,900 | −₹10,000 | Apple, 6.1-inch OLED, 5G, iOS |
| 3 | Xiaomi 14 | 60.35% | ₹59,999 | +₹99 | 5G, very close price |
| 4 | Google Pixel 8 | 59.27% | ₹49,999 | −₹9,901 | 128 GB, OLED, dual camera |
| 5 | Samsung Galaxy S24 | 58.66% | ₹62,999 | +₹3,099 | 5G, similar price |

The Plus model and the iPhone 14 both differ by ₹10,000. The Plus gets more points from shared text and from the way the two prices fall into overlapping bands. The Xiaomi is just ₹99 away but earns zero brand points.

### 2. Lenovo ThinkPad E14 Gen 5 · ₹66,990

[Run business laptop demo through the API](http://127.0.0.1:8000/products/14/similar?top_n=5)

| Rank | Match | Similarity | Price | Difference | Shared attributes |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | Lenovo ThinkPad T14 Gen 4 | 75.45% | ₹98,990 | +₹32,000 | Lenovo, 16 GB RAM, Windows 11 Pro, fingerprint reader |
| 2 | HP ProBook 440 G10 | 74.17% | ₹69,490 | +₹2,500 | Core i5-1335U, business use, Windows 11 Pro |
| 3 | Lenovo IdeaPad Slim 5 | 67.57% | ₹55,990 | −₹11,000 | Lenovo, 16 GB RAM, USB-C |
| 4 | Lenovo LOQ 15 | 61.69% | ₹84,990 | +₹18,000 | Lenovo, 16 GB RAM |
| 5 | Dell Latitude 5440 | 60.52% | ₹75,990 | +₹9,000 | Core i5-1335U, Windows 11 Pro, USB-C |

The ThinkPad T14 earns 35 category points, 15 brand points and 25.45 text points. Its price contribution is zero. That combination narrowly beats the HP ProBook, which earns 19.16 price points and 20.02 text points but no brand points.

### 3. Nike Air Max 270 · ₹13,995

[Run shoe demo through the API](http://127.0.0.1:8000/products/3/similar?top_n=5)

| Rank | Match | Similarity | Price | Difference | Shared attributes |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | Nike Air Max 90 | 93.77% | ₹11,895 | −₹2,100 | Nike, Air Max, walking, lifestyle sneakers |
| 2 | Nike Pegasus 40 | 81.52% | ₹10,995 | −₹3,000 | Nike, mesh upper, cushioning |
| 3 | Nike Air Force 1 '07 | 78.29% | ₹7,495 | −₹6,500 | Nike, walking, cushioned sneakers |
| 4 | New Balance 574 | 62.37% | ₹8,999 | −₹4,996 | Walking, cushioned sneakers |
| 5 | Adidas Samba OG | 61.30% | ₹10,999 | −₹2,996 | Low-top lifestyle sneakers |

The first two shoes both earn all 50 category and brand points. The Air Max 90 earns 24.10 text points, almost twice the Pegasus 40’s 12.31, while their price contributions differ by less than half a point.

## Architecture and code guide

| Layer | Technology and responsibility |
| --- | --- |
| Browser | HTML5, CSS Grid and Flexbox, SVG, ES modules and Fetch render the interface and request JSON. |
| HTTP | Uvicorn runs FastAPI. Pydantic validates parameters and response shapes. |
| Data | Pandas reads and cleans the CSV. The server holds the resulting table in memory. |
| Product recommendations | Scikit-learn builds TF-IDF features. NumPy performs normalization, weighting, cosine similarity and ranking. |
| Customer analytics | Pandas calculates RFM measures; scikit-learn evaluates K-Means models over log-scaled, standardized RFM features. |
| Verification | Pytest, FastAPI TestClient and HTTPX2 exercise the backend. Optional Selenium checks run in Chrome. |

### System architecture

```mermaid
flowchart LR
    U[Browser] <-->|HTTP on localhost| F[FastAPI on Uvicorn]
    F --> S[HTML, CSS, JS and assets]
    F --> R[Product API routes]
    F --> A[Customer analytics routes]
    R --> E[SimilarityEngine]
    A --> K[SegmentationService]
    C[(products.csv)] --> P[Pandas preprocessing]
    P --> M[TF-IDF and NumPy features]
    M --> E
    P --> K
    D[(customers.csv and transactions.csv)] --> Q[Validation and RFM]
    Q --> L[Scaling and K-Means]
    L --> K
```

### Project layout

```text
Similar_Products_Finder/
├── backend/
│   ├── __init__.py
│   ├── main.py                     # App creation, startup and public files
│   ├── config.py                   # Paths, weights, price bands and starting IDs
│   ├── schemas.py                  # Product API request and response models
│   ├── customer_schemas.py         # Customer analytics response models
│   ├── data/
│   │   ├── products.csv
│   │   ├── customers.csv           # Synthetic customer profiles
│   │   └── transactions.csv        # Synthetic order lines
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── health.py
│   │   ├── products.py
│   │   ├── customers.py
│   │   └── segments.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── data_loader.py
│   │   ├── preprocessing.py
│   │   ├── feature_engineering.py
│   │   ├── similarity_engine.py
│   │   ├── customer_data_loader.py
│   │   ├── customer_preprocessing.py
│   │   ├── rfm_analysis.py
│   │   ├── feature_scaling.py
│   │   ├── clustering_engine.py
│   │   ├── segment_labeling.py
│   │   └── segmentation_service.py
│   └── tests/
│       ├── conftest.py
│       ├── test_data.py
│       ├── test_similarity.py
│       ├── test_api.py
│       ├── test_rfm.py
│       ├── test_clustering.py
│       └── test_segmentation_api.py
├── docs/
│   ├── storefront.png
│   ├── demo.png
│   ├── RFM_ANALYSIS.md
│   └── SEGMENT_DEFINITIONS.md
├── frontend/
│   ├── index.html
│   ├── customer-segmentation.html
│   ├── css/
│   │   ├── style.css
│   │   ├── panels.css
│   │   ├── chat.css
│   │   └── segmentation.css
│   ├── js/
│   │   ├── api.js
│   │   ├── app.js
│   │   ├── components.js
│   │   ├── chat.js
│   │   └── segmentation modules
│   └── assets/
│       ├── fonts/                  # Inter and its license
│       ├── icons/, illustrations/, logo/
│       ├── images/                 # Product illustrations and local fallback
│       ├── motion-icons/
│       └── vendor/                 # Chart.js and its license
├── tools/
│   ├── launch.py
│   ├── browser_tests.py
│   ├── segmentation_browser_tests.py
│   ├── generate_customers.py
│   └── imagery.md
├── .gitignore
├── README.md
├── requirements.txt
└── run.bat
```

The development workspace also keeps the earlier teaching example in `.original-prototype/`. Git ignores this local backup, the virtual environment and test output.

### Frontend and backend communication

```mermaid
sequenceDiagram
    actor Visitor
    participant UI as Browser
    participant API as FastAPI
    participant ML as SimilarityEngine
    Visitor->>UI: Search for iPhone 15
    UI->>API: GET /products?search=iPhone%2015
    API-->>UI: Matching products and result count
    Visitor->>UI: Choose a model and request five matches
    UI->>API: GET /products/1/similar?top_n=5
    API->>ML: recommend(1, 5)
    ML-->>API: Source, matches, reasons and scores
    API-->>UI: Validated JSON
    UI-->>Visitor: Ranked cards with price differences
    Visitor->>UI: Compare the first pair
    UI->>API: GET /products/1/compare/11
    API->>ML: compare(1, 11)
    ML-->>API: Contributions and shared tags
    API-->>UI: Comparison JSON
    UI-->>Visitor: Side-by-side details and bars
```

The browser uses relative URLs in [api.js](frontend/js/api.js). [app.js](frontend/js/app.js) coordinates searches, filters, detail views and selection. [components.js](frontend/js/components.js) formats reusable UI elements. [chat.js](frontend/js/chat.js) translates the supported questions into calls to the same API. There is no separate frontend build or server.

## Sample data and preprocessing

[products.csv](backend/data/products.csv) has 15 rows in each of Smartphones, Laptops, Headphones, Smartwatches, Shoes, Men's Fashion, Women's Fashion, Cameras, Home Appliances and Gaming Accessories. Prices span ₹990 to ₹1,29,990 and average ₹25,488.16.

| CSV fields | Meaning |
| --- | --- |
| `product_id` | A unique positive integer used in URLs and to break ties |
| `product_name`, `category`, `brand` | Required display labels |
| `price` | Required nonnegative amount in INR |
| `description` | A short sentence about intended use or features |
| `tags` | Pipe-separated terms such as `5G\|OLED\|USB-C` |
| `specifications` | Pipe-separated pairs such as `Chip: A16 Bionic\|Storage: 128 GB` |
| `image_url` | Local asset path such as `/assets/images/1.webp` |
| `rating`, `stock_status` | Display information. Rating can also sort the catalog. |

### Data preprocessing workflow

```mermaid
flowchart TD
    A[Read CSV as strings] --> B[Check required columns]
    B --> C[Fill optional fields and trim whitespace]
    C --> D{Valid ID, labels and price?}
    D -->|No| X[Skip row and log count]
    D -->|Yes| E[Keep first valid row per ID]
    E --> F[Standardize category and brand]
    F --> G[Validate rating, stock and image path]
    G --> H[Build clean model text and separate search text]
```

- [`load_products()`](backend/services/data_loader.py) reads the CSV into a Pandas DataFrame, a table whose columns have names. Starting with strings lets the program decide what an empty value means.
- [`preprocess_products()`](backend/services/preprocessing.py) fills missing optional text with empty strings and collapses repeated spaces. `parse_prices()` accepts plain numbers and rupee amounts such as `₹1,24,999`. Quote any field containing a comma in the CSV.
- `valid_rows()` drops invalid IDs, missing required labels, bad prices and duplicate IDs. `standardize_labels()` groups case variants and keeps the first spelling, so “HP” retains its capitalization.
- A missing or invalid rating becomes 0. Unrecognized stock becomes `Unknown`. Invalid image paths use [fallback.svg](frontend/assets/images/fallback.svg). The browser can also substitute this file if a photo fails to load.
- `clean_text()` lowercases the name, description, tags and specifications and replaces punctuation with spaces. For example, “USB-C” becomes “usb c”. The readable display fields remain separate. Search also considers brand, category and model names without hyphens.

To add a product, copy the structure of one row, give it a fresh ID and put its image in `frontend/assets/images/`. Save the CSV as UTF-8 and restart the server. Rerunning the preprocessing and fitting TF-IDF can change the scores of existing products because word frequencies and the catalog price range may change.

## Customer Segmentation

The same local server provides a separate customer analytics dashboard. Its bundled profiles and order histories are **synthetic demo data**, generated by [generate_customers.py](tools/generate_customers.py). Names are generated from sample name lists and email addresses use the reserved `example.com` domain. The loader rejects non-demo email domains, and email addresses are not included in API responses or retained in the fitted snapshot. Never replace the sample CSVs with real customer records or expose the service to an untrusted network.

The default analysis window is fixed in [config.py](backend/config.py) to **18 December 2024 through 17 December 2026**, so the sample RFM scores stay reproducible. Cancelled and fully refunded orders remain visible in history but do not count as purchases. Discounts and refunds are reconciled before calculating recency, frequency (distinct orders) and monetary value. Non-buyers remain visible without invented RFM scores.

The dashboard explains the difference between relative 1–5 RFM scores and the clustering inputs. K-Means uses only log-transformed, standardized numerical RFM values—not names, email addresses, product ratings or the descriptive scores. It evaluates candidate cluster counts, applies silhouette and minimum-size checks, and gives each fitted group a human-readable description. The model and analytics are loaded separately from product recommendations, so an unavailable customer dataset does not prevent the storefront from starting.

No serialized model artifact is required or included: customer data is validated and the RFM scaler and K-Means model are fitted in memory when the server starts (and on an explicit dashboard refresh). This is not a supervised churn-training pipeline.

### Three customer demos

Choose **Try Demo** on the dashboard to inspect representative customers selected from the fitted cluster centers. The representatives are calculated from the current snapshot rather than hard-coded customer IDs. See [RFM analysis](docs/RFM_ANALYSIS.md) for a worked synthetic example and [segment definitions](docs/SEGMENT_DEFINITIONS.md) for the labels and interpretation.

## How the model works

### Machine learning pipeline

At startup, [`create_app()`](backend/main.py) sets up a lifespan function that loads the catalog and creates a single `SimilarityEngine` per server process. The following work happens once per startup.

```mermaid
flowchart TD
    A[Clean catalog] --> B[One-hot categories]
    A --> C[TF-IDF of combined text]
    A --> D[Min-max prices and overlapping bands]
    A --> E[One-hot brands]
    B --> F[Normalize each group separately]
    C --> F
    D --> F
    E --> F
    F --> G[Scale each group by square root of its weight]
    G --> H[Concatenate columns into one row per product]
    H --> I[Keep matrix and groups in memory]
```

For this CSV, the matrix has **150 rows × 1,385 columns**. Each row represents one product. Each column measures one attribute. The functions in [feature_engineering.py](backend/services/feature_engineering.py) create four groups.

| Group | Columns | Default weight | How the feature works |
| --- | ---: | ---: | --- |
| Category | 10 | 35% | One column per category |
| Text | 1,297 | 30% | One column per word or model token |
| Price | 11 | 20% | Overlapping price bands |
| Brand | 67 | 15% | One column per brand |

**One-hot encoding.** `one_hot()` uses `pd.get_dummies()`. With the labels Cameras, Laptops and Shoes, a laptop is represented by `[0, 1, 0]`. Two laptops have a dot product of 1. A laptop and a camera have a dot product of 0. Brand uses the same approach. This avoids imposing a numerical order on unrelated names.

**Price normalization.** `normalize_prices()` maps prices into the interval from 0 to 1.

```text
p = (price − lowest price) / (highest price − lowest price)
position = p × (number of bands − 1)
```

`price_features()` divides each product between neighboring positions. If `p = 0.23` and there are 11 bands, position 2.3 gives 0.7 to band 2 and 0.3 to band 3. A product at position 2.4 shares both bands. A distant product at 7.1 shares neither. If all prices are equal, they all map to band 0, avoiding division by zero.

**TF-IDF.** `text_features()` fits scikit-learn’s `TfidfVectorizer` on the combined text. Term frequency counts how often a word occurs in a product. Inverse document frequency gives more influence to words that appear in fewer products. With `N` products and `df` products containing a word, the weight before normalization is

```text
word count × (1 + ln((1 + N) / (1 + df)))
```

For the two descriptions “blue phone” and “phone”, the word “phone” has IDF 1. “Blue” appears only once, so its IDF is `1 + ln(3/2) ≈ 1.405`. The rarer word helps distinguish the two descriptions.

**Weights and normalization.** `unit_rows()` scales each nonzero group to length 1. This keeps a long description from overpowering a short brand vector. `weighted_groups()` multiplies each group by the square root of its weight. Both products carry that factor, so their dot product uses `√0.35 × √0.35 = 0.35` for category. Using 0.35 directly on both rows would make that factor 0.1225.

`np.concatenate()` joins the four blocks horizontally. The engine also keeps them separate for comparison. You can change `WEIGHTS` in [config.py](backend/config.py). Use nonnegative values whose sum is 1, then restart. `HERO_ID` and `DEMO_IDS` select the starting products only.

### Cosine similarity and ranking

Cosine similarity measures how closely two vectors point in the same direction. [`cosine_similarity()`](backend/services/similarity_engine.py) implements the equation with `np.dot()`, `np.linalg.norm()` and guarded division.

```text
cosine(A, B) = (A · B) / (‖A‖ × ‖B‖)
```

Work through a two-feature example by hand.

1. Start with `A = [1, 0]` and `B = [4, 3]`.
2. Multiply matching entries and add them. The dot product is `1 × 4 + 0 × 3 = 4`.
3. Compute the vector lengths. `‖A‖ = √(1² + 0²) = 1` and `‖B‖ = √(4² + 3²) = 5`.
4. Divide to get `4 / (1 × 5) = 0.8`, or **80% similarity**.

If either length is zero, the function returns zero. The product features are nonnegative, so their scores range from 0 to 1. A higher percentage indicates more similar attributes. It says nothing about the probability of buying an item.

```mermaid
flowchart TD
    A[Validate ID and top_n] --> B[Locate the source row by ID]
    B --> C[Compute cosine against every row]
    C --> D[Exclude the selected product]
    D --> E[Sort by decreasing score then increasing ID]
    E --> F[Keep up to top_n rows]
    F --> G[Calculate percentages, price differences and match reasons]
```

`SimilarityEngine.recommend()` scores all products in one matrix operation. `np.lexsort()` uses the product ID to break ties after rounding scores to 14 decimals to remove floating-point noise. The displayed percentage rounds to two decimals. `match_reasons()` uses matching categories, brands, price bands, tags and specifications. “Similar price range” requires overlapping bands and a gap of at most 15% of the higher price.

### Explain a real comparison

For each group, `_contributions()` divides that group’s dot product by the product of the **full vector lengths**, then multiplies by 100. Using the same denominator lets the parts add up even when a group is empty.

For [iPhone 15 versus iPhone 15 Plus](http://127.0.0.1:8000/products/1/compare/11), the breakdown is

```text
35.0000 category + 15.0000 brand + 14.0986 price + 24.3990 text
= 88.4976 percentage points ≈ 88.50% similarity
```

An exact tag match can help explain text similarity. It has no additional bonus outside the TF-IDF score. Some names contain a brand word, so that word can also contribute through text.

### Experiment in Python

From the project root, start `python` inside the activated environment and paste this example. It runs without a web server.

```python
from backend.services.data_loader import load_products
from backend.services.feature_engineering import build_features
from backend.services.similarity_engine import SimilarityEngine

products = load_products()
print(products[["product_name", "price"]].head())
print(build_features(products).shape)  # (150, 1385)

engine = SimilarityEngine(products)
result = engine.recommend(1, top_n=3)
for item in result.recommendations:
    print(item.product_name, item.similarity_percentage, item.reasons)

print(engine.compare(1, 11).contributions.model_dump())
```

The example calls `build_features()` separately to inspect its shape. The web app constructs and reuses the engine’s matrix. To investigate the laptop ranking, try `SimilarityEngine(products, {"category": 0.35, "text": 0.30, "price": 0.35, "brand": 0.0})` and compare `recommend(14, 5)` with the default list.

## API reference

All endpoints below use `GET`. Open [Swagger UI](http://127.0.0.1:8000/docs), expand a route, select **Try it out**, supply values and click **Execute**. The machine-readable schema is available at [openapi.json](http://127.0.0.1:8000/openapi.json).

| Path | Response |
| --- | --- |
| `/health` | Service status, engine readiness, loaded count and CSV presence |
| `/products` | `products`, `total`, `page`, `page_size` and `pages` |
| `/products/{product_id}` | One complete product, with tags as a list and specifications as an object |
| `/products/{product_id}/similar?top_n=5` | `selected_product` and ranked `recommendations` with scores, reasons and signed price differences. Accepts 1–20, default 5. |
| `/products/{product_id}/compare/{other_product_id}` | `product_a`, `product_b`, overall score and percentage, `contributions` in percentage points, absolute `price_difference` and `common_tags` |
| `/categories`, `/brands` | Alphabetized arrays of labels |
| `/stats` | Catalog counts and mean, minimum and maximum prices |
| `/showcase` | Hero product and the three demo starting products from the current catalog |

### Catalog query parameters

[`filter_catalog()`](backend/routes/products.py) combines all active filters, then sorts before taking a page. [`ProductFilters`](backend/schemas.py) validates the parameters.

| Parameter | Accepted values |
| --- | --- |
| `page` | Positive integer, default 1 |
| `page_size` | 1–200, default 12 |
| `category`, `brand` | Case-insensitive label, up to 100 characters each |
| `min_price`, `max_price` | Inclusive nonnegative bounds in rupees. Minimum cannot exceed maximum. |
| `search` | Up to 150 characters. Each term must match the beginning of a word, in any order. |
| `sort` | `featured` (CSV order, default), `price_asc`, `price_desc`, `rating_desc` or `name_asc` |

For example, try [laptops up to ₹60,000, cheapest first](http://127.0.0.1:8000/products?category=Laptops&max_price=60000&sort=price_asc) or [Samsung smartphones](http://127.0.0.1:8000/products?brand=Samsung&category=Smartphones). An empty search result has status 200 and an empty `products` list.

### Request and response lifecycle

```mermaid
flowchart TD
    A[Browser requests a product route] --> B{Engine ready?}
    B -->|No| C[503 Catalog unavailable]
    B -->|Yes| D{Valid parameters?}
    D -->|No| E[422 Validation details]
    D -->|Yes| F{Product ID found?}
    F -->|No| G[404 Product missing]
    F -->|Yes| H[Retrieve product, rank or compare]
    H --> I[Validate response model]
    I --> J[200 JSON to browser]
    H -->|Unexpected exception| K[Log details and send generic 500]
```

IDs must be positive integers. A missing, empty or unusable CSV leaves `/health` reachable with status 503. `dataset_available` reports whether the file exists, so also check `engine_status` to tell whether it loaded.

### Actual API responses

These examples use the bundled sample. The last decimal places of a floating-point score can vary slightly by machine.

**`GET /health`**

```json
{"status":"ok","engine_status":"ready","total_products":150,"dataset_available":true}
```

**`GET /stats`**

```json
{
  "total_products": 150,
  "total_categories": 10,
  "total_brands": 67,
  "average_price": 25488.16,
  "min_price": 990.0,
  "max_price": 129990.0
}
```

**`GET /products/1/similar?top_n=1`**

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/products/1/similar?top_n=1" | ConvertTo-Json -Depth 8
```

<details>
<summary>Show the full response with both products and the reasons</summary>

```json
{
  "selected_product": {
    "product_id": 1,
    "product_name": "Apple iPhone 15",
    "category": "Smartphones",
    "brand": "Apple",
    "price": 59900.0,
    "description": "Capture portraits with a dual camera and follow live updates in the Dynamic Island on a compact OLED screen.",
    "tags": ["5G", "iOS", "OLED", "dual camera", "MagSafe", "USB-C"],
    "specifications": {
      "Display": "6.1 inch OLED",
      "Chip": "A16 Bionic",
      "Storage": "128 GB",
      "Main camera": "48 MP",
      "Colour": "Light blue"
    },
    "image_url": "/assets/images/1.webp",
    "rating": 4.8,
    "stock_status": "In stock"
  },
  "recommendations": [
    {
      "product_id": 11,
      "product_name": "Apple iPhone 15 Plus",
      "category": "Smartphones",
      "brand": "Apple",
      "price": 69900.0,
      "description": "A larger OLED screen suits streaming. The dual camera captures portraits and Dynamic Island shows live updates.",
      "tags": ["5G", "iOS", "OLED", "dual camera", "MagSafe", "USB-C"],
      "specifications": {
        "Display": "6.7 inch OLED",
        "Chip": "A16 Bionic",
        "Storage": "128 GB",
        "Main camera": "48 MP",
        "Colour": "Pink"
      },
      "image_url": "/assets/images/11.webp",
      "rating": 4.7,
      "stock_status": "In stock",
      "similarity_score": 0.8849759609544514,
      "similarity_percentage": 88.5,
      "reasons": [
        "Same category (Smartphones)",
        "Same brand (Apple)",
        "Similar price range",
        "Shared tags (5G, iOS, OLED)",
        "Matching Chip (A16 Bionic)"
      ],
      "price_difference": 10000.0
    }
  ]
}
```

</details>

**`GET /products/999999`** returns HTTP 404 for this catalog.

```json
{"detail":"Product 999999 was not found."}
```

### Customer analytics API

| Path | Response |
| --- | --- |
| `/customers` | Filtered and paginated synthetic profiles; supports name/ID search, segment, RFM numeric ranges and sorting |
| `/customers/{customer_id}` or `/customers/{customer_id}/segment` | Customer RFM details, explanation and monthly purchase history |
| `/customers/{customer_id}/transactions` | Paginated order lines, newest first |
| `/segments/summary` | Customer counts, revenue summaries and representative profiles |
| `/segments/analytics` | Buyer RFM points and fixed-range distributions for charts |
| `/segments/model-metrics` | Fitted scaling parameters, candidate scores and model selection reason |
| `/segments/{segment_id}/customers` | Filtered customer list for a fitted or special segment |
| `POST /segments/refresh` | Revalidate and rebuild the synthetic-data snapshot; send `X-Requested-With: XMLHttpRequest` |
| `/health?include_segmentation=true` | Product and customer-data/model readiness |

Open [Swagger UI](http://127.0.0.1:8000/docs) for parameter schemas. Refresh requires an admin session and the existing request header. Use synthetic data on localhost.

## Testing

Run the backend suite from the project root. It uses an in-process server for API tests, so no running Uvicorn process is required.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

With the environment activated, the equivalent command is `python -m pytest -q`. The same command runs tests for product recommendations and customer analytics.

| File | Coverage |
| --- | --- |
| [test_data.py](backend/tests/test_data.py) | Catalog integrity, nulls, duplicate IDs, rupee formatting, invalid rows and missing files |
| [test_similarity.py](backend/tests/test_similarity.py) | One-hot vectors, min-max scaling, overlapping bands, TF-IDF, dimensions, weights, zero vectors, contributions, exclusions, ties and top-N ranking |
| [test_api.py](backend/tests/test_api.py) | Endpoints, filters, sorting, pagination, request validation, errors, demo scores, comparisons and reuse of fitted features |
| [test_rfm.py](backend/tests/test_rfm.py) | Order reconciliation, refunds, RFM aggregation, tied percentile scores and sample profiles |
| [test_clustering.py](backend/tests/test_clustering.py) | Scaling, candidate selection, small cohorts, repeatability and cluster explanations |
| [test_segmentation_api.py](backend/tests/test_segmentation_api.py) | Synthetic customer privacy, segment summaries, filtering, transactions, health and refresh failure isolation |

The ranking test uses a second mathematical route. It normalizes the vectors and calculates `1 − squared_distance / 2`, which equals cosine similarity for unit vectors. It checks the order and scores for all five result counts on each demo. The sample integrity and demo tests assume the supplied catalog.

### Verify customer segmentation

The customer tests use only the generated sample records and in-process requests. They verify the fixed analysis window, net treatment of discounts and refunds, non-buyer handling, deterministic clustering and that email addresses are not returned by the API. No browser server is required for these tests.

### Optional browser tests

Install Chrome and start the app on `127.0.0.1:8000`. In another terminal at the project root, run the following. Selenium may download a compatible driver on first use.

```powershell
.\.venv\Scripts\python.exe -m pip install selenium
.\.venv\Scripts\python.exe tools\browser_tests.py
```

The suite passed in headless Chrome with Selenium 4.55.0. It checked the catalog, filter combinations, sort order, pagination, keyboard shortcuts, dark mode, all three demos, all five recommendation counts, comparisons and the finder bot. It checked displayed scores and reasons against the API, decoded all 150 product images and exercised the fallback. Chrome reported no severe console errors.

The responsive checks covered 1920 × 1080, 1440 × 900, 1366 × 768, 1024 × 768, 768 × 1024, 430 × 932, 390 × 844, 375 × 667 and 320 × 568. The tests simulate viewport dimensions with reduced motion. Physical touchscreen behavior and other browsers remain untested.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `python` is unavailable | Run `py -3 --version` and use `py -3 -m venv .venv` if it reports Python 3.11 or newer. |
| A package is missing | Run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` from the folder containing `run.bat`. |
| Port 8000 is busy | Check the health link first. Reuse the running server or stop your earlier Uvicorn terminal with Ctrl+C. |
| The browser shows no catalog | Visit the local app URL through FastAPI. Opening `index.html` directly bypasses the API. |
| Health returns 503 | Read the server log. Check the CSV path, headers, UTF-8 encoding and required values, then restart. |
| CSV edits appear unchanged | Restart Uvicorn to rebuild the matrix. Development reload primarily watches Python source files. |

## Limitations and future work

| Current behavior | Possible improvement |
| --- | --- |
| TF-IDF measures shared words. Synonyms and alternate units may look unrelated. | Standardize units and add a small dictionary of domain synonyms. |
| All categories share the same price scale. A ₹3,000 gap affects shoes and laptops differently in practice. | Evaluate category-specific price bands against human judgments. |
| Category earns points without imposing a hard filter. Larger result counts can include other categories and out-of-stock products. | Offer optional same-category and availability constraints. |
| The dense feature matrix fits this small catalog. Each query scans every product. | Use sparse storage and measure indexed retrieval on larger catalogs. |
| The finder recognizes a fixed set of intents. The sample has no human relevance labels. | Add more query patterns and collect labeled pairs to evaluate top-five relevance. |

## Assets and credits

The product illustrations were generated for this sample. See the [image prompts](tools/imagery.md) for their source descriptions. The bundled Inter font is by the Inter Project Authors and distributed under the [SIL Open Font License](frontend/assets/fonts/OFL.txt).
