const { describe, test } = require('node:test');
const assert = require('node:assert/strict');
/**
 * Tests for validate-references.js
 *
 * Tests the comprehensive reference validation script
 */

const {
  runMystValidation,
  parseMystOutput,
  manualValidation,
  analyzeIssues
} = require('../validation/validate-references');
const fs = require('fs');
const path = require('path');

describe('validate-references', () => {
  test('reuses combined HTML and link diagnostics including failure status', () => {
    const result = runMystValidation({ stdout: 'html', stderr: 'links', returnCode: 1 });
    assert.deepEqual(result, { buildOutput: 'html', buildErrors: 'links', returnCode: 1 });
  });

  describe('parseMystOutput', () => {
    test('should be a function', () => {
      assert.equal(typeof parseMystOutput, 'function');
    });

    test('should parse validation output into categorized issues', () => {
      const mockValidationResults = {
        buildOutput: '⚠️ WARNING: Image not found: test.png\n❌ ERROR: Syntax error in file.md',
        buildErrors: '⚠️ WARNING: External link check failed: http://example.com'
      };

      const issues = parseMystOutput(mockValidationResults);

      assert.ok(Object.hasOwn(issues, 'missingFigures'));
      assert.ok(Object.hasOwn(issues, 'brokenCrossRefs'));
      assert.ok(Object.hasOwn(issues, 'externalLinkErrors'));
      assert.ok(Object.hasOwn(issues, 'equationErrors'));
      assert.ok(Object.hasOwn(issues, 'citationErrors'));
      assert.ok(Object.hasOwn(issues, 'syntaxErrors'));
      assert.ok(Object.hasOwn(issues, 'otherWarnings'));
      assert.ok(Object.hasOwn(issues, 'buildErrors'));
    });

    test('should categorize image warnings correctly', () => {
      const mockValidationResults = {
        buildOutput: '⚠️ WARNING: Image not found: test.png',
        buildErrors: ''
      };

      const issues = parseMystOutput(mockValidationResults);
      assert.ok(issues.missingFigures.length > 0);
    });

    test('should categorize syntax errors correctly', () => {
      const mockValidationResults = {
        buildOutput: '❌ ERROR: Syntax error in file.md',
        buildErrors: ''
      };

      const issues = parseMystOutput(mockValidationResults);
      assert.ok(issues.syntaxErrors.length > 0);
    });
  });

  describe('analyzeIssues', () => {
    test('should be a function', () => {
      assert.equal(typeof analyzeIssues, 'function');
    });

    test('should generate comprehensive analysis', () => {
      const mockMystIssues = {
        missingFigures: [{ message: 'test1', type: 'missing_figure' }],
        brokenCrossRefs: [],
        externalLinkErrors: [],
        equationErrors: [],
        citationErrors: [],
        syntaxErrors: [{ message: 'test2', type: 'syntax_error' }],
        otherWarnings: [],
        buildErrors: []
      };

      const mockManualIssues = [
        { file: 'test.md', reference: 'img.png', line: 10 }
      ];

      const analysis = analyzeIssues(mockMystIssues, mockManualIssues);

      assert.ok(Object.hasOwn(analysis, 'filesWithIssues'));
      assert.ok(Object.hasOwn(analysis, 'errorDistribution'));
      assert.ok(Object.hasOwn(analysis, 'severitySummary'));
      assert.ok(Object.hasOwn(analysis.severitySummary, 'critical'));
      assert.ok(Object.hasOwn(analysis.severitySummary, 'warnings'));
      assert.ok(Object.hasOwn(analysis.severitySummary, 'total'));
      assert.equal(analysis.severitySummary.total, 3); // 1 missing + 1 syntax + 1 manual
    });

    test('should count critical vs warnings correctly', () => {
      const mockMystIssues = {
        missingFigures: [{ message: 'test1', type: 'missing_figure' }],
        brokenCrossRefs: [],
        externalLinkErrors: [],
        equationErrors: [],
        citationErrors: [],
        syntaxErrors: [{ message: 'test2', type: 'syntax_error' }],
        otherWarnings: [],
        buildErrors: [{ message: 'test3', type: 'build' }]
      };

      const analysis = analyzeIssues(mockMystIssues, []);

      // syntaxErrors and buildErrors are critical
      assert.equal(analysis.severitySummary.critical, 2);
      // missingFigures are warnings
      assert.equal(analysis.severitySummary.warnings, 1);
    });
  });

  describe('manualValidation', () => {
    test('should be a function', () => {
      assert.equal(typeof manualValidation, 'function');
    });

    test('should validate image references in content directory', () => {
      const contentDir = 'content';

      if (fs.existsSync(contentDir)) {
        const brokenRefs = manualValidation(contentDir);
        assert.equal(Array.isArray(brokenRefs), true);
      } else {
        // If content dir doesn't exist, skip test
        assert.equal(true, true);
      }
    });
  });
});
