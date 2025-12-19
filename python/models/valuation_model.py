"""
XGBoost ensemble model for aircraft valuation.
"""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, Optional, Tuple

from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, VotingRegressor
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
import xgboost as xgb
import joblib


class ValuationModel:
    """Ensemble model combining XGBoost, Random Forest, and Gradient Boosting."""
    
    AIRCRAFT_SPECS = {
        'B737-800': {'base': 48e6, 'dep': 0.040, 'category': 'NB'},
        'B737 MAX 8': {'base': 58e6, 'dep': 0.035, 'category': 'NB'},
        'A320neo': {'base': 55e6, 'dep': 0.032, 'category': 'NB'},
        'A321neo': {'base': 65e6, 'dep': 0.030, 'category': 'NB'},
        'B787-9': {'base': 145e6, 'dep': 0.038, 'category': 'WB'},
        'A350-900': {'base': 155e6, 'dep': 0.036, 'category': 'WB'},
    }
    
    def __init__(self):
        self.models = {}
        self.ensemble = None
        self.scaler = StandardScaler()
        self.encoders = {}
        self.feature_names = []
        self.is_trained = False
    
    def generate_training_data(self, n: int = 5000) -> pd.DataFrame:
        """Generate synthetic training data."""
        np.random.seed(42)
        data = []
        
        for _ in range(n):
            ac_type = np.random.choice(list(self.AIRCRAFT_SPECS.keys()))
            spec = self.AIRCRAFT_SPECS[ac_type]
            
            age = np.random.uniform(0.5, 25)
            util = np.random.uniform(2500, 4500)
            hours = int(age * util)
            cycles = int(hours / np.random.uniform(1.5, 4))
            hrs_to_check = int(np.random.uniform(0, 6000))
            
            # Calculate value with realistic adjustments
            base_dep = spec['base'] * ((1 - spec['dep']) ** age)
            hrs_adj = 1 - ((hours - age * 3500) / (age * 3500 + 1)) * 0.05
            maint_adj = 1 + (hrs_to_check / 6000 - 0.5) * 0.05
            market_val = base_dep * np.clip(hrs_adj, 0.85, 1.15) * maint_adj
            market_val *= (1 + np.random.uniform(-0.05, 0.05))
            
            data.append({
                'aircraft_type': ac_type,
                'category': spec['category'],
                'age': round(age, 1),
                'hours': hours,
                'cycles': cycles,
                'hrs_per_cycle': round(hours / max(cycles, 1), 2),
                'annual_util': int(util),
                'hrs_to_check': hrs_to_check,
                'base_value': int(spec['base']),
                'market_value': int(max(market_val, spec['base'] * 0.1))
            })
        
        return pd.DataFrame(data)
    
    def prepare_features(self, df: pd.DataFrame, fit: bool = False) -> np.ndarray:
        """Prepare feature matrix."""
        df = df.copy()
        
        # Derived features
        df['age_sq'] = df['age'] ** 2
        df['util_ratio'] = df['annual_util'] / 4000
        df['maint_score'] = df['hrs_to_check'] / 6000
        
        # Encode categoricals
        for col in ['aircraft_type', 'category']:
            if col in df.columns:
                if fit:
                    self.encoders[col] = LabelEncoder()
                    df[f'{col}_enc'] = self.encoders[col].fit_transform(df[col])
                else:
                    df[f'{col}_enc'] = df[col].apply(
                        lambda x: self.encoders[col].transform([x])[0] 
                        if x in self.encoders[col].classes_ else -1
                    )
        
        # Feature columns
        self.feature_names = [
            'age', 'hours', 'cycles', 'hrs_per_cycle', 'annual_util', 
            'hrs_to_check', 'base_value', 'age_sq', 'util_ratio', 'maint_score',
            'aircraft_type_enc', 'category_enc'
        ]
        self.feature_names = [f for f in self.feature_names if f in df.columns]
        
        X = df[self.feature_names].values
        
        if fit:
            return self.scaler.fit_transform(X)
        return self.scaler.transform(X)
    
    def train(self, df: pd.DataFrame = None) -> Dict:
        """Train the ensemble model."""
        if df is None:
            df = self.generate_training_data()
        
        X = self.prepare_features(df, fit=True)
        y = df['market_value'].values
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        
        # Train models
        self.models['xgb'] = xgb.XGBRegressor(
            n_estimators=300, max_depth=8, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, random_state=42
        )
        self.models['xgb'].fit(X_train, y_train)
        
        self.models['rf'] = RandomForestRegressor(
            n_estimators=200, max_depth=15, min_samples_split=5,
            random_state=42, n_jobs=-1
        )
        self.models['rf'].fit(X_train, y_train)
        
        self.models['gb'] = GradientBoostingRegressor(
            n_estimators=200, max_depth=6, learning_rate=0.05, random_state=42
        )
        self.models['gb'].fit(X_train, y_train)
        
        # Ensemble
        self.ensemble = VotingRegressor([
            ('xgb', self.models['xgb']),
            ('rf', self.models['rf']),
            ('gb', self.models['gb'])
        ], weights=[0.4, 0.35, 0.25])
        self.ensemble.fit(X_train, y_train)
        
        self.is_trained = True
        
        # Evaluate
        metrics = {}
        for name, model in {**self.models, 'ensemble': self.ensemble}.items():
            pred = model.predict(X_test)
            metrics[name] = {
                'mae': mean_absolute_error(y_test, pred),
                'rmse': np.sqrt(mean_squared_error(y_test, pred)),
                'mape': np.mean(np.abs((y_test - pred) / y_test)) * 100,
                'r2': r2_score(y_test, pred)
            }
        
        return metrics
    
    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Predict market values."""
        if not self.is_trained:
            raise ValueError("Model not trained")
        X = self.prepare_features(df)
        return self.ensemble.predict(X)
    
    def predict_with_confidence(self, df: pd.DataFrame) -> Dict:
        """Predict with confidence intervals."""
        X = self.prepare_features(df)
        
        preds = np.stack([m.predict(X) for m in self.models.values()], axis=1)
        mean_pred = self.ensemble.predict(X)
        std_pred = np.std(preds, axis=1)
        
        return {
            'prediction': mean_pred,
            'std': std_pred,
            'lower': mean_pred - 1.645 * std_pred,
            'upper': mean_pred + 1.645 * std_pred,
            'confidence': 1 - np.clip(std_pred / np.abs(mean_pred), 0, 0.5) * 2
        }
    
    def feature_importance(self) -> pd.DataFrame:
        """Get feature importance from all models."""
        imp = pd.DataFrame({
            'feature': self.feature_names,
            'xgb': self.models['xgb'].feature_importances_,
            'rf': self.models['rf'].feature_importances_,
            'gb': self.models['gb'].feature_importances_
        })
        imp['avg'] = imp[['xgb', 'rf', 'gb']].mean(axis=1)
        return imp.sort_values('avg', ascending=False)
    
    def save(self, path: str = 'models/valuation_model.pkl'):
        Path(path).parent.mkdir(exist_ok=True)
        joblib.dump({
            'models': self.models,
            'ensemble': self.ensemble,
            'scaler': self.scaler,
            'encoders': self.encoders,
            'feature_names': self.feature_names
        }, path)
    
    @classmethod
    def load(cls, path: str) -> 'ValuationModel':
        data = joblib.load(path)
        model = cls()
        model.models = data['models']
        model.ensemble = data['ensemble']
        model.scaler = data['scaler']
        model.encoders = data['encoders']
        model.feature_names = data['feature_names']
        model.is_trained = True
        return model


if __name__ == '__main__':
    model = ValuationModel()
    metrics = model.train()
    
    print("\n=== Model Performance ===")
    for name, m in metrics.items():
        print(f"{name}: MAE=${m['mae']:,.0f}, MAPE={m['mape']:.2f}%, R²={m['r2']:.4f}")
    
    print("\n=== Feature Importance ===")
    print(model.feature_importance().head(10))
    
    # Test prediction
    test = pd.DataFrame([{
        'aircraft_type': 'B737-800', 'category': 'NB',
        'age': 8, 'hours': 28000, 'cycles': 16000,
        'hrs_per_cycle': 1.75, 'annual_util': 3500,
        'hrs_to_check': 3500, 'base_value': 48000000
    }])
    
    result = model.predict_with_confidence(test)
    print(f"\n=== Test Prediction ===")
    print(f"B737-800, 8 years, 28k hours")
    print(f"Predicted: ${result['prediction'][0]:,.0f}")
    print(f"Range: ${result['lower'][0]:,.0f} - ${result['upper'][0]:,.0f}")
    print(f"Confidence: {result['confidence'][0]*100:.1f}%")
    
    model.save()
